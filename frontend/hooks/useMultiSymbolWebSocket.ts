'use client';

import { useEffect, useRef, useState } from 'react';
import { getSessionToken } from '@/lib/session';
import { notifyAlert } from '@/lib/realtime';
import type { Signal, WebSocketMessage } from '@/types';

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000';
export interface SymbolRealtimeUpdate {
  symbol: string;
  price?: number;
  signal?: Signal;
  message: WebSocketMessage;
}

export interface MultiSymbolWebSocketOptions {
  onUpdate?: (update: SymbolRealtimeUpdate) => void;
  onOffline?: (offline: boolean) => void;
}

export function buildMultiSymbolWebSocketUrl(symbols: string[], baseUrl = WS_URL): string {
  const url = new URL(`${baseUrl.replace(/\/$/, '')}/ws`);
  url.searchParams.set('symbols', symbols.join(','));
  const sessionToken = getSessionToken();
  if (sessionToken) url.searchParams.set('session_token', sessionToken);
  return url.toString().replace(/^http/, 'ws');
}

export function useMultiSymbolWebSocket(
  symbols: string[],
  options: MultiSymbolWebSocketOptions = {}
) {
  const [connected, setConnected] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);
  const retryRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const attemptRef = useRef(0);
  const symbolsKey = [
    ...new Set(symbols.map((symbol) => symbol.trim().toUpperCase()).filter(Boolean)),
  ]
    .sort()
    .join(',');

  useEffect(() => {
    if (!symbolsKey) {
      setConnected(false);
      options.onOffline?.(false);
      return;
    }
    let disposed = false;
    const connect = () => {
      if (disposed) return;
      const socket = new WebSocket(buildMultiSymbolWebSocketUrl(symbolsKey.split(',')));
      socketRef.current = socket;
      socket.onopen = () => {
        if (disposed || socket !== socketRef.current) return;
        attemptRef.current = 0;
        setConnected(true);
        options.onOffline?.(false);
      };
      socket.onmessage = (event) => {
        if (disposed || socket !== socketRef.current) return;
        try {
          const message = JSON.parse(event.data) as WebSocketMessage;
          if (message.type === 'alert_triggered') {
            notifyAlert(message.payload);
            return;
          }
          if (message.symbol) {
            options.onUpdate?.({
              symbol: message.symbol,
              price: message.type === 'price' ? message.price : undefined,
              signal: message.type === 'signal' ? (message.payload as Signal) : undefined,
              message,
            });
          }
        } catch {
          // Ignore malformed realtime messages.
        }
      };
      socket.onerror = () => {
        if (disposed || socket !== socketRef.current) return;
        setConnected(false);
        options.onOffline?.(true);
      };
      socket.onclose = () => {
        if (socket !== socketRef.current) return;
        setConnected(false);
        if (!disposed) {
          options.onOffline?.(true);
          const delay = Math.min(30000, 1000 * 2 ** attemptRef.current++);
          retryRef.current = setTimeout(connect, delay);
        }
      };
    };
    const reconnect = () => {
      if (retryRef.current) clearTimeout(retryRef.current);
      socketRef.current?.close(1000);
      connect();
    };
    connect();
    window.addEventListener('session-changed', reconnect);
    return () => {
      window.removeEventListener('session-changed', reconnect);
      disposed = true;
      if (retryRef.current) clearTimeout(retryRef.current);
      socketRef.current?.close(1000);
      socketRef.current = null;
    };
  }, [symbolsKey, options.onOffline, options.onUpdate]);

  return { connected, offline: !connected && Boolean(symbolsKey) };
}
