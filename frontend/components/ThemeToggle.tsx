'use client';

import { Moon, Sun } from 'lucide-react';
import { useStore } from '@/lib/store';

export function ThemeToggle() {
  const setPreferences = useStore((s) => s.setPreferences);
  return (
    <button
      className="theme-toggle"
      type="button"
      onClick={() => {
        const dark = document.documentElement.classList.contains('dark');
        setPreferences({ display: { theme: dark ? 'light' : 'dark' } });
      }}
    >
      <span className="day-only">
        <Moon size={18} />
        <span className="sr-only">Switch to dark mode</span>
      </span>
      <span className="night-only">
        <Sun size={18} />
        <span className="sr-only">Switch to light mode</span>
      </span>
    </button>
  );
}
