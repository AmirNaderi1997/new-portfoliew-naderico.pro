import { expect, it, vi } from 'vitest';
import {
  readMotionSession,
  writeMotionSession,
  MOTION_SESSION_KEY,
} from './motionSession';
vi.mock('./artApi', () => ({ ART_API_URL: 'https://api.test' }));
it('ignores corrupt, foreign API, and invalid job identifiers', () => {
  localStorage.setItem(MOTION_SESSION_KEY, '{');
  expect(readMotionSession().job).toBeNull();
  const session = readMotionSession();
  writeMotionSession({
    ...session,
    job: { id: '../not-a-job', format: 'reel', prompt: 'x' },
  });
  expect(readMotionSession().job).toBeNull();
  const data = JSON.parse(localStorage.getItem(MOTION_SESSION_KEY)!);
  data.api = 'https://another.test';
  data.draft.prompt = 'foreign';
  localStorage.setItem(MOTION_SESSION_KEY, JSON.stringify(data));
  expect(readMotionSession().draft.prompt).toBe('');
});
it('continues without storage when the browser denies access', () => {
  const spy = vi.spyOn(window.localStorage, 'getItem').mockImplementation(() => {
    throw new Error('denied');
  });
  expect(readMotionSession().job).toBeNull();
  spy.mockRestore();
  const write = vi.spyOn(window.localStorage, 'setItem').mockImplementation(() => {
    throw new Error('full');
  });
  expect(() => writeMotionSession(readMotionSession())).not.toThrow();
  write.mockRestore();
});
