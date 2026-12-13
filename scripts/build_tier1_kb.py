"""Build the private Tier-1 analytical database from authorized offline files."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "contracts/python")]

from rift_oracle.adapters.kb.ddragon_structural import Catalog
from rift_oracle.adapters.kb.grid_kb import GridAdapter
from rift_oracle.adapters.kb.leaguepedia import LeaguepediaAdapter
from rift_oracle.adapters.kb.oracles_elixir import OraclesElixirAdapter
from rift_oracle.adapters.kb.riot_soloq import RiotSoloqAdapter
from rift_oracle.kb_store import build_kb


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ddragon", type=Path, action="append", required=True, help="Repeat per patch edition")
    parser.add_argument("--oracles-elixir", type=Path, action="append", default=[])
    parser.add_argument("--synthetic", action="store_true", help="Label a fictional verification bundle")
    parser.add_argument("--grid", type=Path)
    parser.add_argument("--tournament-to-league", type=Path)
    parser.add_argument("--leaguepedia", type=Path)
    parser.add_argument("--soloq-roster", type=Path)
    parser.add_argument("--soloq-matches", type=Path)
    args = parser.parse_args()
    if bool(args.soloq_roster) != bool(args.soloq_matches):
        parser.error("Supply both SoloQ files")
    soloq = RiotSoloqAdapter(args.soloq_roster, args.soloq_matches) if args.soloq_roster else None
    if args.output.is_symlink() or Path(str(args.output) + ".sha256.json").is_symlink():
        parser.error("Refusing to replace a symlink")
    target = args.output.resolve()
    if target.is_relative_to(ROOT):
        parser.error("Write the KB outside the repository")
    inputs = [*args.ddragon, *args.oracles_elixir, args.grid, args.tournament_to_league, args.leaguepedia,
              args.soloq_roster, args.soloq_matches]
    if any(p and p.resolve() in (target, Path(str(target)+".sha256.json")) for p in inputs):
        parser.error("Output conflicts with a source")
    sources = [OraclesElixirAdapter(args.oracles_elixir)]
    if args.grid:
        mapping = json.loads(args.tournament_to_league.read_text()) if args.tournament_to_league else {}
        sources.append(GridAdapter(args.grid, mapping))
    if args.leaguepedia:
        sources.append(LeaguepediaAdapter(args.leaguepedia))
    print(json.dumps(build_kb(args.output, Catalog(args.ddragon), sources, synthetic=args.synthetic, soloq=soloq), sort_keys=True))


if __name__ == "__main__":
    main()
