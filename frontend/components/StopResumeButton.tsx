"use client";
import { useState, useRef } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Square, Play, Loader2, CheckCircle, XCircle } from "lucide-react";

type UIState = "idle" | "prompt" | "loading" | "success" | "error";

interface Props {
  paused: boolean;
  disabled?: boolean; // true while a cycle is actively running
}

export function StopResumeButton({ paused, disabled }: Props) {
  const [state, setState] = useState<UIState>("idle");
  const [errorMsg, setErrorMsg] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  function open() {
    if (disabled) return;
    setState("prompt");
    setTimeout(() => inputRef.current?.focus(), 40);
  }

  function cancel() {
    setState("idle");
    setErrorMsg("");
    if (inputRef.current) inputRef.current.value = "";
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const password = inputRef.current?.value ?? "";
    if (!password) return;
    setState("loading");

    const endpoint = paused ? "/api/resume" : "/api/pause";

    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password }),
      });

      if (res.status === 401) { flash("error", "Wrong password", "prompt"); return; }
      if (res.status === 409) { flash("error", paused ? "Not paused" : "Already paused", "idle"); return; }
      if (res.status === 403) { flash("error", "Not configured", "idle"); return; }
      if (!res.ok)            { flash("error", "Server error",   "idle"); return; }

      setState("success");
      if (inputRef.current) inputRef.current.value = "";
      setTimeout(() => setState("idle"), 2000);
    } catch {
      flash("error", "Request failed", "idle");
    }
  }

  function flash(s: UIState, msg: string, next: UIState) {
    setErrorMsg(msg);
    setState(s);
    setTimeout(() => { setState(next); if (next === "idle") setErrorMsg(""); }, 1400);
  }

  const isResume = paused;

  return (
    <div className="mt-2 pt-3 border-t border-white/[0.06] light:border-black/[0.06]">
      <AnimatePresence mode="wait">

        {state === "idle" && (
          <motion.button
            key="trigger"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            onClick={open}
            disabled={disabled}
            className={`flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-widest transition-colors disabled:opacity-25 disabled:cursor-not-allowed ${
              isResume
                ? "text-amber-400/70 hover:text-amber-400"
                : "text-white/35 light:text-black/35 hover:text-red-400"
            }`}
          >
            {isResume
              ? <><Play size={10} />Resume cycles</>
              : <><Square size={10} />Stop cycles</>
            }
          </motion.button>
        )}

        {(state === "prompt" || state === "loading") && (
          <motion.form
            key="form"
            initial={{ opacity: 0, y: 3 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 3 }}
            transition={{ duration: 0.15 }}
            onSubmit={submit}
            className="flex items-center gap-2"
          >
            <input
              ref={inputRef}
              type="password"
              placeholder="Password"
              disabled={state === "loading"}
              className="flex-1 bg-white/[0.04] light:bg-black/[0.04] border border-white/10 light:border-black/10 rounded-xl px-3 py-1.5 text-xs text-white light:text-black placeholder-white/20 light:placeholder-black/20 outline-none focus:border-white/25 light:focus:border-black/25 transition-colors disabled:opacity-40 font-mono"
            />
            <button
              type="submit"
              disabled={state === "loading"}
              className={`shrink-0 border rounded-xl px-3 py-1.5 text-[11px] font-mono transition-colors disabled:opacity-40 flex items-center ${
                isResume
                  ? "bg-amber-400/10 border-amber-400/25 text-amber-400 hover:bg-amber-400/20"
                  : "bg-red-400/10 border-red-400/25 text-red-400 hover:bg-red-400/20"
              }`}
            >
              {state === "loading"
                ? <Loader2 size={11} className="animate-spin" />
                : isResume ? "Resume" : "Stop"
              }
            </button>
            <button
              type="button"
              onClick={cancel}
              disabled={state === "loading"}
              className="shrink-0 text-white/15 hover:text-white/40 transition-colors text-xs disabled:opacity-30"
            >
              ✕
            </button>
          </motion.form>
        )}

        {state === "success" && (
          <motion.div
            key="ok"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className={`flex items-center gap-1.5 text-[11px] font-mono ${isResume ? "text-amber-400" : "text-white/50"}`}
          >
            <CheckCircle size={11} />
            {isResume ? "Cycles resumed" : "Cycles stopped"}
          </motion.div>
        )}

        {state === "error" && (
          <motion.div
            key="err"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="flex items-center gap-1.5 text-[11px] font-mono text-red-400"
          >
            <XCircle size={11} />
            {errorMsg}
          </motion.div>
        )}

      </AnimatePresence>
    </div>
  );
}
