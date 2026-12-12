'use client';

import type { ReactNode } from 'react';
import { TimezoneProvider } from '@/components/TimezoneSettings';
import { ThemeController } from '@/components/ThemeController';
import { useAppInit } from '@/hooks/useAppInit';
import { useStore } from '@/lib/store';
import { ToastContainer } from '@/components/ui/toast';

export function AppProviders({ children }: { children: ReactNode }) {
  useAppInit();
  const toasts = useStore((s) => s.toasts);

  return (
    <TimezoneProvider>
      <ThemeController />
      {children}
      <ToastContainer toasts={toasts} onRemove={useStore.getState().removeToast} />
    </TimezoneProvider>
  );
}
