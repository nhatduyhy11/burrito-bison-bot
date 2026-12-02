// Diagnostics for the isolated battle page: console.error keeps stacks; ?trace=Module.method
// records the first throw with its stack.

// Game code often catches and console.error()s; keep the stacks so the cause is visible.
export function captureErrors({ M, report, step }) {
  report.errors = [];
  const origError = console.error;
  console.error = function (...args) {
    const err = args.find((a) => a instanceof Error);
    if (report.errors.length < 20) {
      report.errors.push({
        msg: args.map((a) => (a instanceof Error ? String(a) : typeof a === "object" ? "[obj]" : String(a))).join(" ").slice(0, 300),
        stack: String((err || new Error()).stack).split("\n").slice(1, 8).map((l) => l.trim()).join(" | "),
        tick: report.tick,
      });
    }
    return origError.apply(this, args);
  };

  // Game code that catches and logs only String(err) loses the stack. ?trace=Module.method,...
  // wraps those methods so the first throw is recorded with its stack (diagnostics only).
  for (const spec of (new URLSearchParams(location.search).get("trace") || "").split(",").filter(Boolean)) {
    const [mod, meth] = spec.split(".");
    let proto;
    try { proto = M(mod).prototype; } catch (e) { step("trace: no such module", spec); continue; }
    const orig = proto[meth];
    if (typeof orig !== "function") { step("trace: no such method", spec); continue; }
    proto[meth] = function () {
      try { return orig.apply(this, arguments); } catch (e) {
        report.errors.push({ msg: `throw in ${spec}: ${e}`, stack: String(e && e.stack).split("\n").slice(1, 9).map((l) => l.trim()).join(" | "), tick: report.tick });
        throw e;
      }
    };
  }
}
