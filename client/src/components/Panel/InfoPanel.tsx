import infoContent from '../../content/information.md?raw';
import { MarkdownSections } from './MarkdownSections';
import styles from './InfoPanel.module.css';

const InfoPanelBody = () => (
  <MarkdownSections text={infoContent} contentClassName={styles.content} linkClassName={styles.link} />
);

export { InfoPanelBody };
