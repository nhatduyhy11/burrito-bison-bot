// Setup page state <-> profile JSON (the format web/battle/profile.js reads).
// Entry point re-exporting the split modules: state.js (state shape + normalize),
// export.js (toProfile), import.js (fromProfile).
export * from "./state.js";
export { toProfile } from "./export.js";
export { fromProfile } from "./import.js";
