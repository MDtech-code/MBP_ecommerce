// shared/lib/historyState.ts — typed reader for react-router's location.state.
export function readHistoryState<T extends object>(state: unknown): Partial<T> {
  if (typeof state === "object" && state !== null) {
    return state as Partial<T>;
  }
  return {};
}