"use client";
import { useState, useRef } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Play, Loader2, CheckCircle, XCircle } from "lucide-react";

type State = "idle" | "prompt" | "loading" | "success" | "error";

export function ForceRunButton({ disabled }: { disabled?: boolean }) {
  const [state, setState] = useState<State>("idle");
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

    try {
      const res = await fetch("/api/run-now", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password }),
      });

      if (res.status === 401) { flash("error", "Wrong password", "prompt"); return; }
      if (res.status === 409) { flash("error", "Already running", "idle");  return; }
      if (res.status === 403) { flash("error", "Not configured",  "idle");  return; }
      if (!res.ok)            { flash("error", "Server error",    "idle");  return; }

      setState("success");
      if (inputRef.current) inputRef.current.value = "";
      setTimeout(() => setState("idle"), 2000);
    } catch {
      flash("error", "Request failed", "idle");
    }
  }

  function flash(s: State, msg: string, next: State) {
    setErrorMsg(msg);
    setState(s);
    setTimeout(() => { setState(next); if (next === "idle") setErrorMsg(""); }, 1400);
  }

  return (
    <div className="mt-4 pt-4 border-t border-white/[0.06] light:border-black/[0.06]">
      <AnimatePresence mode="wait">

        {state === "idle" && (
          <motion.button
            key="trigger"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            onClick={open}
            disabled={disabled}
            className="flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-widest text-white/45 light:text-black/45 hover:text-lime transition-colors disabled:opacity-25 disabled:cursor-not-allowed"
          >
            <Play size={10} />
            Force run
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
              className="shrink-0 bg-lime/10 border border-lime/25 text-lime rounded-xl px-3 py-1.5 text-[11px] font-mono hover:bg-lime/20 transition-colors disabled:opacity-40 flex items-center"
            >
              {state === "loading" ? <Loader2 size={11} className="animate-spin" /> : "Run"}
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
            className="flex items-center gap-1.5 text-[11px] font-mono text-lime"
          >
            <CheckCircle size={11} />
            Cycle started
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
