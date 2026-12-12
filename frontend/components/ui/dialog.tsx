'use client';

import * as React from 'react';
import { cn } from '@/lib/utils';

interface DialogProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  children: React.ReactNode;
}

interface DialogContentProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
}

const Dialog = ({ open, onOpenChange, children }: DialogProps) => {
  const [isOpen, setIsOpen] = React.useState(open ?? false);

  React.useEffect(() => {
    if (open !== undefined) {
      setIsOpen(open);
    }
  }, [open]);

  const handleOpenChange = (newOpen: boolean) => {
    setIsOpen(newOpen);
    onOpenChange?.(newOpen);
  };

  return (
    <DialogContext.Provider value={{ open: isOpen, onOpenChange: handleOpenChange }}>
      {children}
    </DialogContext.Provider>
  );
};

const DialogContext = React.createContext<{
  open: boolean;
  onOpenChange: (open: boolean) => void;
}>({
  open: false,
  onOpenChange: () => {},
});

const DialogTrigger = ({ children, asChild }: { children: React.ReactNode; asChild?: boolean }) => {
  const { onOpenChange } = React.useContext(DialogContext);

  if (asChild && React.isValidElement(children)) {
    return React.cloneElement(children, {
      onClick: () => onOpenChange(true),
    } as React.HTMLAttributes<HTMLElement>);
  }

  return (
    <div onClick={() => onOpenChange(true)} style={{ display: 'inline-block' }}>
      {children}
    </div>
  );
};

// Nested dialogs can unmount in either order during navigation.
let scrollLocks = 0;
let originalOverflow = '';

const DialogContent = React.forwardRef<HTMLDivElement, DialogContentProps>(
  ({ className, children, ...props }, ref) => {
    const { open, onOpenChange } = React.useContext(DialogContext);

    const layer = React.useRef<HTMLDivElement>(null);
    React.useEffect(() => {
      if (!open || !layer.current) return;
      const previous = document.activeElement as HTMLElement | null;
      if (scrollLocks === 0) originalOverflow = document.body.style.overflow;
      scrollLocks++;
      document.body.style.overflow = 'hidden';
      layer.current.querySelector('button')?.focus();
      return () => {
        scrollLocks--;
        if (scrollLocks === 0) document.body.style.overflow = originalOverflow;
        previous?.focus();
      };
    }, [open]);

    if (!open) return null;

    return (
      <>
        <div
          ref={layer}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-3"
          onClick={(e) => {
            if (e.target === e.currentTarget) onOpenChange(false);
          }}
          onKeyDown={(e) => {
            if (e.defaultPrevented || !e.currentTarget.contains(e.target as Node)) return;
            if (e.key === 'Escape') {
              e.stopPropagation();
              onOpenChange(false);
            }
            if (e.key === 'Tab') {
              const items = Array.from(
                e.currentTarget.querySelectorAll<HTMLElement>(
                  'button,input,textarea,select,a[href],[tabindex]'
                )
              ).filter(
                (n) => n.tabIndex >= 0 && !n.matches(':disabled') && n.getClientRects().length
              );
              const first = items[0],
                last = items[items.length - 1];
              if (e.shiftKey && document.activeElement === first) {
                e.preventDefault();
                last.focus();
              }
              if (!e.shiftKey && document.activeElement === last) {
                e.preventDefault();
                first.focus();
              }
            }
          }}
        >
          <div
            ref={ref}
            role="dialog"
            aria-modal="true"
            className={cn(
              'ledger-dialog relative w-full max-w-lg overflow-y-auto border border-t-2 border-t-text-primary bg-card p-4 sm:p-6',
              'animate-in fade-in-0 zoom-in-95',
              className
            )}
            {...props}
          >
            <button
              onClick={() => onOpenChange(false)}
              className="absolute right-3 top-3 p-1 hover:text-accent-primary"
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="24"
                height="24"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <line x1="18" y1="6" x2="6" y2="18"></line>
                <line x1="6" y1="6" x2="18" y2="18"></line>
              </svg>
              <span className="sr-only">Close</span>
            </button>
            {children}
          </div>
        </div>
      </>
    );
  }
);
DialogContent.displayName = 'DialogContent';

const DialogHeader = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('flex flex-col space-y-1.5 text-center sm:text-left', className)} {...props} />
);

const DialogTitle = React.forwardRef<HTMLHeadingElement, React.HTMLAttributes<HTMLHeadingElement>>(
  ({ className, ...props }, ref) => (
    <h2 ref={ref} className={cn('ledger-section-title pr-8', className)} {...props} />
  )
);
DialogTitle.displayName = 'DialogTitle';

const DialogDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => (
  <p ref={ref} className={cn('text-sm text-muted-foreground', className)} {...props} />
));
DialogDescription.displayName = 'DialogDescription';

const DialogFooter = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div
    className={cn('flex flex-col-reverse sm:flex-row sm:justify-end sm:space-x-2', className)}
    {...props}
  />
);
DialogFooter.displayName = 'DialogFooter';

export {
  Dialog,
  DialogTrigger,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
};
