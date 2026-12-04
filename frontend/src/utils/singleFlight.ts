export function singleFlight<T, A extends unknown[]>(operation: (...args: A) => Promise<T>) {
  let active: Promise<T> | null = null;
  return (...args: A): Promise<T> => {
    if (active) return active;
    const request = operation(...args).finally(() => { if (active === request) active = null; });
    active = request;
    return request;
  };
}
