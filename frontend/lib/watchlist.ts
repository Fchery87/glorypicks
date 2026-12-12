import { useStore } from './store';
import { apiFetch } from './session';
import type { Watchlist } from '@/types';

export function useActiveList(): Watchlist | undefined {
  return useStore(
    (s) => s.watchlists.find((list) => list.id === s.selectedWatchlistId) ?? s.watchlists[0]
  );
}

export async function changeList(
  list: Watchlist | undefined,
  changes: Partial<Pick<Watchlist, 'name' | 'symbols'>> | null
) {
  const { addToast, updateWatchlist, addWatchlist, deleteWatchlist, setSelectedWatchlist } =
    useStore.getState();
  const url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/watchlist`;
  const name = changes?.name ?? list?.name ?? 'My watchlist';
  const symbols = changes?.symbols ?? list?.symbols ?? [];
  if (symbols.length > 50 || name.length > 50 || !name.trim()) {
    addToast('Use a name of 1–50 characters and up to 50 markets.', 'error');
    return false;
  }
  const local = list?.user_id === 'local-user';
  const response = local
    ? null
    : await apiFetch(list ? `${url}/${encodeURIComponent(list.id)}` : url, {
        method: changes === null ? 'DELETE' : list ? 'PUT' : 'POST',
        body: changes ? JSON.stringify({ name, symbols }) : undefined,
      }).catch(() => null);
  if (response && !response.ok && response.status !== 404) {
    addToast('Unable to save watchlist.', 'error');
    return false;
  }
  if (!response && list && !local) {
    addToast('Unable to reach the server. Try again.', 'error');
    return false;
  }
  if (changes === null && list) {
    deleteWatchlist(list.id);
    return true;
  }
  const now = new Date().toISOString();
  const saved: Watchlist | null = response?.ok
    ? await response.json().catch(() => null)
    : {
        id: list?.id ?? `wl-${Date.now()}`,
        user_id: 'local-user',
        created_at: list?.created_at ?? now,
        updated_at: now,
        name,
        symbols,
      };
  if (!saved?.id || !Array.isArray(saved.symbols) || !saved.name) {
    addToast('Could not confirm the watchlist save. Please retry.', 'error');
    return false;
  }
  if (list) updateWatchlist(saved);
  else addWatchlist(saved);
  setSelectedWatchlist(saved.id);
  if (!response?.ok) addToast('Watchlist saved on this device.', 'info');
  return true;
}
