import { useEffect, useState } from "react";
import { api } from "./api";

const objectives = {
  FIRST_SCUTTLE: "Scuttle",
  FIRST_DRAGON: "First Drake",
  VOIDGRUBS: "Grubs",
  SECOND_DRAGON: "Second Drake (earliest)",
  RIFT_HERALD: "Herald",
  BARON_NASHOR: "Baron",
};

export function useObjectiveClocks(seriesPatch: string | null) {
  const patch = seriesPatch === "fixture-2" ? "26.1" : seriesPatch ?? "";
  const [data, setData] = useState<{ patch: string; times: Record<string, string> }>();
  useEffect(() => {
    if (!/^\d{1,3}\.\d{1,2}$/.test(patch)) return;
    const controller = new AbortController();
    api.tacticalRuleset(patch, controller.signal).then(rules => {
      if (!controller.signal.aborted && rules.patch === patch) {
        setData({ patch, times: Object.fromEntries(rules.windows.map(w => [w.event, w.timing])) });
      }
    }).catch(() => { /* Manual entry remains available without verified clocks. */ });
    return () => controller.abort();
  }, [patch]);
  const times = data?.patch === patch ? data.times : {};
  const presets = Object.entries(objectives).flatMap(([event, name]) => {
    const time = times[event];
    if (!time || !/^\d\d:\d\d$/.test(time)) return [];
    const minutes = time.endsWith(":00") ? Number(time.slice(0, 2)) + "m " : "";
    return [{ time, label: minutes + name }];
  });
  return { presets, FIRST_SCUTTLE: times.FIRST_SCUTTLE, VOIDGRUBS: times.VOIDGRUBS };
}
