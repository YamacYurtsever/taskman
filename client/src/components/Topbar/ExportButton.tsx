import { DownloadIcon } from '../icons';
import styles from './ThemeToggle.module.css';

// Saves everything the user owns as a JSON file. The server answers with an attachment, so
// this just points the browser at it: the page stays where it is and the file downloads.
const ExportButton = () => (
  <button
    className={styles.themeToggle}
    title="Download your data (JSON)"
    onClick={() => window.location.assign('/api/export')}
  >
    <DownloadIcon />
  </button>
);

export { ExportButton };
