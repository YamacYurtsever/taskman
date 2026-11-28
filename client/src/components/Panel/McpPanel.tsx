import { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';
import type { McpConnection } from '../../lib/types';
import styles from './McpPanel.module.css';

const PERMISSION_LABELS: Record<string, string> = {
  read: 'Read only',
  write: 'Read & write',
  delete: 'Read, write & delete',
};

const permissionLabel = (scopes: string[]) =>
  PERMISSION_LABELS[scopes.includes('delete') ? 'delete' : scopes.includes('write') ? 'write' : 'read'];

const McpPanelHeader = () => <h2 className={styles.title}>Connected agents</h2>;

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
      <p className={styles.intro}>
        AI agents connected through the MCP connector at <code>{window.location.origin}/mcp</code>.
        Revoking signs the agent out immediately.
      </p>
      {connections === null && <p>Loading...</p>}
      {connections?.length === 0 && <div className="empty">No agents connected</div>}
      {connections?.map(conn => (
        <div key={conn.id} className={styles.connection}>
          <div className={styles.info}>
            <div className={styles.name}>{conn.clientName}</div>
            <div className={styles.meta}>
              {permissionLabel(conn.scopes)} · connected {new Date(conn.createdAt).toLocaleDateString()}
            </div>
          </div>
          <button className={styles.revoke} onClick={() => revoke(conn)}>Revoke</button>
        </div>
      ))}
    </div>
  );
};

export { McpPanelHeader, McpPanelBody };
