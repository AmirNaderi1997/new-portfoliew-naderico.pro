import { ART_API_URL } from './artApi';

export const IMAGE_API_URL = ART_API_URL;

const TIMEOUT_MS = 200_000;
const MAX_IMAGE_BYTES = 12 * 1024 * 1024;

export class ImageApiError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = 'ImageApiError';
    this.status = status;
  }
}

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

/** Ask the proxy for actual PNG bytes. A failed request never produces a substitute image. */
export async function requestImage(
  baseUrl: string,
  prompt: string,
  options: { fetchImpl?: FetchLike; signal?: AbortSignal } = {},
): Promise<Blob> {
  if (!baseUrl) throw new ImageApiError('image proxy is not configured');
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  const onAbort = () => controller.abort();
  options.signal?.addEventListener('abort', onAbort);

  try {
    const fetchImpl = options.fetchImpl ?? fetch;
    const response = await fetchImpl(`${baseUrl}/image`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt }),
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new ImageApiError(
        `image proxy responded ${response.status}`,
        response.status,
      );
    }
    if (!response.headers.get('content-type')?.startsWith('image/png')) {
      throw new ImageApiError('image proxy returned an unexpected format');
    }
    const image = await response.blob();
    if (image.size === 0 || image.size > MAX_IMAGE_BYTES) {
      throw new ImageApiError('image proxy returned an invalid image');
    }
    return image;
  } catch (error) {
    if (error instanceof ImageApiError) throw error;
    throw new ImageApiError('image proxy is unreachable');
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener('abort', onAbort);
  }
}
