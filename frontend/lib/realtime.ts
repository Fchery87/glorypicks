import type { AlertTriggered } from '@/types';
import { useStore } from './store';

const delivered = new Set<string>();

// The terminal, watchlist and screener may subscribe to the same instrument.
export function notifyAlert(
  alert: Pick<AlertTriggered, 'alert_id' | 'triggered_at' | 'symbol' | 'message'>
) {
  if (!alert?.alert_id || !alert.triggered_at || !alert.symbol || !alert.message) return;
  const key = `${alert.alert_id}:${alert.triggered_at}`;
  if (delivered.has(key)) return;
  delivered.add(key);
  if (delivered.size > 200) delivered.delete(delivered.values().next().value!);
  const { addToast, alerts, updateAlert } = useStore.getState();
  addToast(`${alert.symbol}: ${alert.message}`, 'info');
  if (alerts.some((a) => a.id === alert.alert_id)) {
    updateAlert(alert.alert_id, { status: 'triggered', triggered_at: alert.triggered_at });
  }
}

// Schedule the next poll only after the previous request has settled. The caller
// owns error presentation and checks the signal before committing a result.
export function pollMarket(load: (signal: AbortSignal) => Promise<void>, repeat = true) {
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  async function run() {
    await load(controller.signal);
    if (repeat && !controller.signal.aborted) timer = setTimeout(run, 60000);
  }
  void run();
  return () => {
    controller.abort();
    clearTimeout(timer);
  };
}
