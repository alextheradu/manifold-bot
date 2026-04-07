"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";

/**
 * Animates a numeric value change on a DOM element using GSAP.
 * Gives an odometer / slot-machine counting effect.
 */
export function useAnimatedCounter(
  value: number,
  elementRef: React.RefObject<HTMLElement | null>,
  formatter: (n: number) => string,
  options?: { duration?: number; ease?: string }
) {
  const { duration = 0.9, ease = "power3.out" } = options ?? {};
  const tweenObj = useRef({ val: value });
  const isFirst = useRef(true);

  useEffect(() => {
    if (isFirst.current) {
      isFirst.current = false;
      tweenObj.current.val = value;
      if (elementRef.current) elementRef.current.textContent = formatter(value);
      return;
    }

    gsap.killTweensOf(tweenObj.current);
    gsap.to(tweenObj.current, {
      val: value,
      duration,
      ease,
      onUpdate() {
        if (elementRef.current) {
          elementRef.current.textContent = formatter(Math.round(tweenObj.current.val));
        }
      },
    });
  }, [value]); // eslint-disable-line react-hooks/exhaustive-deps
}
