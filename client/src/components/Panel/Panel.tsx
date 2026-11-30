import { useEffect, useRef } from 'react';
import type { CSSProperties, ReactNode } from 'react';
import { cx } from '../../lib/utils';
import { ArrowLeftIcon, ArrowRightIcon } from '../icons';
import styles from './Panel.module.css';

export type PanelSize = number | 'full' | null;

type PanelProps = {
  closing?: boolean;
  onClose: () => void;
  panelSize?: PanelSize;
  onResize?: (size: PanelSize) => void;
  resizable?: boolean;
  header?: ReactNode;
  // Buttons shown just left of the close button, in the same container so they align.
  headerActions?: ReactNode;
  // When provided, a back button is shown at the left of the header.
  onBack?: () => void;
  // Likewise for forward.
  onForward?: () => void;
  // The least width the page beside the panel keeps (px); it varies by page. The panel
  // snaps to full width rather than leaving less, and is never wider than leaves it.
  minContentWidth?: number;
  // Always show the back/forward buttons, dimmed while their handler is missing.
  showHistory?: boolean;
  children: ReactNode;
};

const MIN_PANEL_W = 420;
const FULL_SNAP_RATIO = 0.85;
// Guarantees at least one card column (--card-max-w) plus its padding stays visible
// before the panel is allowed to snap to full-width, regardless of the ratio above. The
// calendar and daysheet pages need more room than that (see App.tsx).
const MIN_CONTENT_W = 320;

const Panel = ({
  closing = false,
  onClose,
  panelSize = null,
  onResize,
  resizable = false,
  header,
  headerActions,
  onBack,
  onForward,
  showHistory = false,
  minContentWidth = MIN_CONTENT_W,
  children,
}: PanelProps) => {
  const panelRef = useRef<HTMLDivElement>(null);
  const dragAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => dragAbortRef.current?.abort();
  }, []);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      const target = e.target as HTMLElement;
      if (target.closest('[data-task-edit]')) return;
      onClose();
    };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, [onClose]);

  const handlePointerDown = (e: React.PointerEvent) => {
    const rect = panelRef.current?.getBoundingClientRect();
    const containerRect = panelRef.current?.parentElement?.getBoundingClientRect();
    if (!rect || !containerRect || !onResize) return;

    const startX = e.clientX;
    const startWidth = rect.width;
    const fullThreshold = Math.min(
      containerRect.width * FULL_SNAP_RATIO,
      containerRect.width - minContentWidth,
    );

    dragAbortRef.current?.abort();
    const controller = new AbortController();
    dragAbortRef.current = controller;
    document.body.style.userSelect = 'none';

    window.addEventListener('pointermove', (moveEvent: PointerEvent) => {
      const rawWidth = startWidth + (startX - moveEvent.clientX);
      onResize(rawWidth >= fullThreshold ? 'full' : Math.max(MIN_PANEL_W, rawWidth));
    }, { signal: controller.signal });

    window.addEventListener('pointerup', () => {
      document.body.style.userSelect = '';
      controller.abort();
    }, { signal: controller.signal });
  };

  const panelStyle: CSSProperties | undefined = !resizable
    ? undefined
    : panelSize === 'full'
      ? { width: '100%', borderLeft: 'none' }
      : typeof panelSize === 'number'
        ? { width: `${panelSize}px`, maxWidth: `calc(100% - ${minContentWidth}px)` }
        : undefined;

  return (
    <div className={cx(styles.panel, closing && styles.closing)} style={panelStyle} ref={panelRef}>
      {resizable && (
        <div className={styles.resizeHandle} onPointerDown={handlePointerDown} />
      )}
      <div className={cx(styles.header, (showHistory || onBack || onForward) && styles.hasLeading)}>
        {(showHistory || onBack || onForward) && (
          <div className={styles.headerLeading}>
            <button className={styles.headerBtn} onClick={onBack} disabled={!onBack} title="Back">
              <ArrowLeftIcon size={14} />
            </button>
            <button className={styles.headerBtn} onClick={onForward} disabled={!onForward} title="Forward">
              <ArrowRightIcon size={14} />
            </button>
          </div>
        )}
        {header}
        <div className={styles.headerActions}>
          {headerActions}
          <button className={styles.headerBtn} onClick={onClose} title="Close (Esc)">✕</button>
        </div>
      </div>
      <div className={styles.body}>{children}</div>
    </div>
  );
};

export { Panel };
