// Top-level side effect: patches a global at import time.
globalThis.__patched = true;
export const marker = 1;
