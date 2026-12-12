// Throwaway comparison: should the dashboard lead with price, discovery, or the setup?
import { Suspense } from 'react';
import { notFound } from 'next/navigation';
import Studio from './Studio';
import './prototype.css';

export const metadata = { title: 'GloryPicks • Dashboard prototypes' };

export default function PrototypePage() {
  if (process.env.NODE_ENV === 'production') notFound();
  return (
    <Suspense>
      <Studio />
    </Suspense>
  );
}
