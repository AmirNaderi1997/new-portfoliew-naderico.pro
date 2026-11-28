export type Coin = {
  id: string;
  name: string;
  symbol: string;
  current_price: number;
  price_change_percentage_24h: number | null;
  sparkline_in_7d: { price: number[] } | null;
};

export const COINS_URL =
  'https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=10&page=1&sparkline=true';

const BINANCE_PAIR_IDS: Record<string, string[]> = {
  BTCUSDT: ['bitcoin'],
  ETHUSDT: ['ethereum'],
  XRPUSDT: ['ripple'],
  BNBUSDT: ['binancecoin'],
  USDCUSDT: ['usd-coin', 'tether'],
  SOLUSDT: ['solana'],
  TRXUSDT: ['tron'],
  DOGEUSDT: ['dogecoin'],
  ADAUSDT: ['cardano'],
};

export type LivePrice = {
  id: string;
  current_price: number;
  price_change_percentage_24h: number;
};

export type LiveStatus = 'connecting' | 'live' | 'disconnected';

export function connectLivePrices(
  onPrice: (price: LivePrice) => void,
  onStatus: (status: LiveStatus) => void,
): () => void {
  const streams = Object.keys(BINANCE_PAIR_IDS)
    .map((pair) => `${pair.toLowerCase()}@ticker`)
    .join('/');
  let socket: WebSocket | undefined;
  let reconnectTimer = 0;
  let closed = false;

  const connect = () => {
    if (closed) return;
    onStatus('connecting');
    socket = new WebSocket(`wss://data-stream.binance.vision/stream?streams=${streams}`);
    socket.onopen = () => onStatus('live');
    socket.onmessage = (event) => {
      try {
        const message: unknown = JSON.parse(String(event.data));
        if (typeof message !== 'object' || message === null || !('data' in message))
          return;
        const data = message.data;
        if (
          typeof data !== 'object' ||
          data === null ||
          !('s' in data) ||
          !('c' in data) ||
          !('P' in data)
        )
          return;

        const pair = data.s;
        const price = Number(data.c);
        const change = Number(data.P);
        if (
          typeof pair !== 'string' ||
          !Number.isFinite(price) ||
          !Number.isFinite(change)
        )
          return;

        for (const id of BINANCE_PAIR_IDS[pair] ?? []) {
          const isTether = id === 'tether';
          onPrice({
            id,
            current_price: isTether ? 1 / price : price,
            price_change_percentage_24h: isTether ? -change : change,
          });
        }
      } catch {
        // Ignore malformed stream messages and keep the socket alive.
      }
    };
    socket.onerror = () => socket?.close();
    socket.onclose = () => {
      if (closed) return;
      onStatus('disconnected');
      reconnectTimer = window.setTimeout(connect, 3000);
    };
  };

  connect();
  return () => {
    closed = true;
    window.clearTimeout(reconnectTimer);
    socket?.close();
  };
}

export async function fetchCoins(signal?: AbortSignal): Promise<Coin[]> {
  const response = await fetch(COINS_URL, signal ? { signal } : undefined);
  if (!response.ok) throw new Error(`CoinGecko ${response.status}`);
  const data: unknown = await response.json();
  if (!Array.isArray(data)) throw new Error('Invalid CoinGecko response');
  return data.filter(
    (item): item is Coin =>
      typeof item === 'object' &&
      item !== null &&
      typeof item.id === 'string' &&
      typeof item.name === 'string' &&
      typeof item.current_price === 'number',
  );
}

export function sparklinePoints(prices: number[], width = 100, height = 32): string {
  if (prices.length < 2) return '';
  const min = Math.min(...prices);
  const range = Math.max(...prices) - min || 1;
  return prices
    .map(
      (price, index) =>
        `${((index / (prices.length - 1)) * width).toFixed(1)},${(height - ((price - min) / range) * height).toFixed(1)}`,
    )
    .join(' ');
}
