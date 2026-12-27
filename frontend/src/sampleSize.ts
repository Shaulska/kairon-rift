// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
export function gameCount(count: number) {
  return count + (count === 1 ? " game" : " games");
}

export function winRecord(wins: number, games: number) {
  return wins + (wins === 1 ? " win" : " wins") + " / " + gameCount(games);
}

export function mapCount(count: number) {
  return count + (count === 1 ? " map" : " maps");
}

export function stageCount(count: number) {
  return count + (count === 1 ? " stage match" : " stage matches");
}

// These counts are part of the server's scouting templates, including older saved plans.
export function scoutingSamples(text: string) {
  return text
    .replace(/\(eligible n=(\d+)\)\.$/, (_, n) => "(" + mapCount(Number(n)) + " in scope).")
    .replace(/\(n=(\d+), cutoff /, (_, n) => "(" + mapCount(Number(n)) + ", cutoff ")
    .replace(/, n=(\d+)\)/g, (_, n) => ", " + mapCount(Number(n)) + ")")
    .replace(/(\(as of [^,]+), n=(\d+), /, (_, date, n) => date + ", " + mapCount(Number(n)) + ", ");
}
