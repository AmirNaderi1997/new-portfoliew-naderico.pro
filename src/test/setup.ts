import '@testing-library/jest-dom/vitest';
import { beforeEach } from 'vitest';

/**
 * A real in-memory Web Storage implementation for tests.
 *
 * Why this exists: Node 22+ ships an experimental `localStorage` global that is only
 * usable with `--localstorage-file`, and it shadows the one jsdom would otherwise
 * provide — so `window.localStorage.clear` is not a function under Vitest's jsdom
 * environment. Rather than skip the persistence tests, we install a conformant Storage
 * so "the language choice survives a reload" is genuinely exercised.
 */
class MemoryStorage implements Storage {
  #entries = new Map<string, string>();

  get length(): number {
    return this.#entries.size;
  }

  clear(): void {
    this.#entries.clear();
  }

  getItem(key: string): string | null {
    return this.#entries.get(String(key)) ?? null;
  }

  key(index: number): string | null {
    return [...this.#entries.keys()][index] ?? null;
  }

  removeItem(key: string): void {
    this.#entries.delete(String(key));
  }

  setItem(key: string, value: string): void {
    this.#entries.set(String(key), String(value));
  }
}

const memoryStorage = new MemoryStorage();

Object.defineProperty(window, 'localStorage', {
  configurable: true,
  value: memoryStorage,
});

beforeEach(() => {
  memoryStorage.clear();
});
