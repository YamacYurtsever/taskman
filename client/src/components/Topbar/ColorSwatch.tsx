import { useRef } from 'react';
import { cssColorToHex } from '../../lib/theme';
import themeStyles from './ThemeToggle.module.css';
import styles from './ColorSwatch.module.css';

type ColorSwatchProps = {
  // The user's override, or null when using the default.
  color: string | null;
  // The CSS variable holding the color in effect (override or default), e.g. '--accent'.
  cssVar: string;
  title: string;
  onChange: (color: string | null) => void;
};

// A squarish swatch of one configurable color. Click opens the native color picker;
// right-click resets to the default.
const ColorSwatch = ({ color, cssVar, title, onChange }: ColorSwatchProps) => {
  const inputRef = useRef<HTMLInputElement>(null);

  const open = () => {
    const input = inputRef.current;
    if (!input) return;
    // Defaults may be oklch(); the picker needs a hex starting value.
    input.value = color ?? cssColorToHex(getComputedStyle(document.documentElement).getPropertyValue(cssVar));
    input.click();
  };

  return (
    <button
      className={`${themeStyles.themeToggle} ${styles.button}`}
      title={`${title} (right-click to reset)`}
      onClick={open}
      onContextMenu={e => {
        e.preventDefault();
        onChange(null);
      }}
    >
      <span className={styles.swatch} style={{ background: `var(${cssVar})` }} />
      <input
        ref={inputRef}
        className={styles.hiddenInput}
        type="color"
        tabIndex={-1}
        defaultValue="#000000"
        onChange={e => onChange(e.target.value)}
      />
    </button>
  );
};

export { ColorSwatch };
