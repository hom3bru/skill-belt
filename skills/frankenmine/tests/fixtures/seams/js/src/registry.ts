export const handlers: Record<string, unknown> = {};
export let installed = 0;
export function register(name: string) {
  return (target: unknown) => { handlers[name] = target; installed += 1; };
}
