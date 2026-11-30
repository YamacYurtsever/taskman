import { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';
import type { McpConnection } from '../../lib/types';
import { cx } from '../../lib/utils';
import { DeleteIcon } from '../icons';
import styles from './McpPanel.module.css';

// Permission levels, cumulative: each one includes the ones before it.
const LEVELS = [
  { scope: 'read', letter: 'R', label: 'Read' },
  { scope: 'write', letter: 'W', label: 'Read & write' },
  { scope: 'delete', letter: 'X', label: 'Read, write & delete' },
];

const levelOf = (scopes: string[]) =>
  Math.max(0, ...LEVELS.map((l, i) => (scopes.includes(l.scope) ? i : 0)));

const McpPanelBody = () => {
  const [connections, setConnections] = useState<McpConnection[] | null>(null);

  const load = useCallback(async () => {
    const res = await api.mcpConnections();
    setConnections(res?.connections ?? []);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const revoke = async (conn: McpConnection) => {
    if (!confirm(`Revoke access for ${conn.clientName}?`)) return;
    await api.mcpRevoke(conn.id);
    await load();
  };

  return (
    <div className={styles.content}>
      {connections?.length === 0 && <div className="empty">No agents connected</div>}
      {!!connections?.length && (
        <div className={styles.group}>
          {connections.map(conn => {
            const level = levelOf(conn.scopes);
            return (
              <div key={conn.id} className={styles.row}>
                <button
                  className={cx('action-btn del', styles.revoke)}
                  title={`Revoke ${conn.clientName}`}
                  onClick={() => revoke(conn)}
                >
                  <DeleteIcon />
                </button>
                <span className={styles.name}>{conn.clientName}</span>
                <span className={styles.level} title={LEVELS[level].label} aria-label={LEVELS[level].label}>
                  {LEVELS.map((l, i) => (
                    <span key={l.scope} className={cx(styles.segment, i <= level && styles.segmentOn)}>
                      {l.letter}
                    </span>
                  ))}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export { McpPanelBody };
