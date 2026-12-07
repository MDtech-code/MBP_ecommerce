import { useState, useEffect } from "react";

export interface CountdownResult {
  secondsLeft: number;
  isActive: boolean;
  formatted: string;
}

export function useCountdown(
  targetIso: string | null | undefined,
): CountdownResult {
  const [prevTargetIso, setPrevTargetIso] = useState(targetIso);
  const [secondsLeft, setSecondsLeft] = useState<number>(() =>
    _secondsUntil(targetIso),
  );

  if (targetIso !== prevTargetIso) {
    setPrevTargetIso(targetIso);
    setSecondsLeft(_secondsUntil(targetIso));
  }

  useEffect(() => {
    if (!targetIso) return;

    const id = setInterval(
      () => setSecondsLeft(_secondsUntil(targetIso)),
      1000,
    );

    return () => clearInterval(id);
  }, [targetIso]);

  const minutes = Math.floor(secondsLeft / 60);
  const seconds = secondsLeft % 60;

  return {
    secondsLeft,
    isActive: secondsLeft > 0,
    formatted: `${minutes}:${seconds.toString().padStart(2, "0")}`,
  };
}

const _secondsUntil = (targetIso: string | null | undefined): number => {
  if (!targetIso) return 0;
  const target = new Date(targetIso).getTime();
  return Number.isFinite(target)
    ? Math.max(0, Math.round((target - Date.now()) / 1000))
    : 0;
};