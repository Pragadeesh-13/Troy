export interface CacheOptions {
  /** Bypass a warm cache entry and refresh it from the backend. */
  fresh?: boolean;
}

type CacheEntry<T> = { expiresAt: number; data: T };

const responseCache = new Map<string, CacheEntry<unknown>>();
const inflightRequests = new Map<string, Promise<unknown>>();
let cacheGeneration = 0;

/**
 * Deduplicates concurrent GETs and optionally serves short-lived cached reference data.
 * Generation checks prevent a stale in-flight response from repopulating the cache after
 * a mutation invalidation or a fresher request.
 */
export function cachedGet<T>(
  path: string,
  ttlMs: number,
  fetcher: () => Promise<T>,
  options?: CacheOptions
): Promise<T> {
  if (!options?.fresh) {
    if (ttlMs > 0) {
      const cached = responseCache.get(path) as CacheEntry<T> | undefined;
      if (cached && cached.expiresAt > Date.now()) return Promise.resolve(cached.data);
    }
    const pending = inflightRequests.get(path) as Promise<T> | undefined;
    if (pending) return pending;
  } else {
    cacheGeneration += 1;
  }

  const generation = cacheGeneration;
  const promise = fetcher()
    .then((data) => {
      if (ttlMs > 0 && generation === cacheGeneration) {
        responseCache.set(path, { expiresAt: Date.now() + ttlMs, data });
      }
      return data;
    })
    .finally(() => {
      if (inflightRequests.get(path) === promise) inflightRequests.delete(path);
    });
  inflightRequests.set(path, promise);
  return promise;
}

export function invalidateApiCache(prefix?: string): void {
  cacheGeneration += 1;
  if (!prefix) {
    responseCache.clear();
    inflightRequests.clear();
    return;
  }
  for (const key of responseCache.keys()) {
    if (key.startsWith(prefix)) responseCache.delete(key);
  }
  for (const key of inflightRequests.keys()) {
    if (key.startsWith(prefix)) inflightRequests.delete(key);
  }
}
