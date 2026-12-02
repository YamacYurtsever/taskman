import type { PropsWithChildren, SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  size?: number;
};

const Icon = ({ children, size = 12, ...rest }: PropsWithChildren<IconProps>) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 16 16"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.8}
    strokeLinecap="round"
    strokeLinejoin="round"
    {...rest}
  >
    {children}
  </svg>
);

const CheckIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M3 8.5l3 3L13 5" />
  </Icon>
);

const DeleteIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M3 3l10 10M13 3L3 13" />
  </Icon>
);

const ContinueIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M4 4l4 4-4 4" />
    <path d="M9 4l4 4-4 4" />
  </Icon>
);

const SkipIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M3 3l7 5-7 5V3z" />
    <path d="M12 3v10" />
  </Icon>
);

const ArrowLeftIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M13 8H3M7 4L3 8l4 4" />
  </Icon>
);

const ArrowRightIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M3 8h10M9 4l4 4-4 4" />
  </Icon>
);

const ChevronLeftIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M10 12L6 8l4-4" />
  </Icon>
);

const ChevronRightIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M6 4l4 4-4 4" />
  </Icon>
);

const ChevronDownIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M4 6l4 4 4-4" />
  </Icon>
);

const PlusIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M8 3v10M3 8h10" />
  </Icon>
);

const EditIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M12 2l2 2-9 9-3 1 1-3 9-9z" />
  </Icon>
);

const DuplicateIcon = (props: IconProps) => (
  <Icon {...props}>
    <rect x="5" y="5" width="8" height="8" rx="1.5" />
    <path d="M3 10V4.5A1.5 1.5 0 014.5 3H10" />
  </Icon>
);

const MoveIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M3 8h10M9 4l4 4-4 4" />
  </Icon>
);

const LayersIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M8 3l6 3.2-6 3.2-6-3.2L8 3z" />
    <path d="M2 9.6L8 12.8l6-3.2" />
    <path d="M2 12.4L8 15.6l6-3.2" />
  </Icon>
);

const MenuIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M3 4h10M3 8h10M3 12h10" />
  </Icon>
);

const NoteIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M4 2h6l4 4v8a1 1 0 01-1 1H4a1 1 0 01-1-1V3a1 1 0 011-1z" />
    <path d="M10 2v4h4" />
    <path d="M6 9h5M6 12h3" />
  </Icon>
);

const PinIcon = (props: IconProps) => (
  <Icon fill="currentColor" stroke="none" opacity={0.5} {...props}>
    <path
      fillRule="evenodd"
      d="M4.25 3A1.25 1.25 0 0 1 5.5 1.75h5A1.25 1.25 0 0 1 11.75 3v.45a1.25 1.25 0 0 1-.48.98L10.2 5.27v1.1l1.93 1.93a.75.75 0 0 1-.33 1.26l-3.05.76v3.93a.75.75 0 0 1-1.5 0v-3.93l-3.05-.76a.75.75 0 0 1-.33-1.26L5.8 6.37v-1.1L4.73 4.43a1.25 1.25 0 0 1-.48-.98z"
    />
  </Icon>
);

const PinFilledIcon = (props: IconProps) => (
  <Icon fill="currentColor" stroke="none" {...props}>
    <path
      fillRule="evenodd"
      d="M4.25 3A1.25 1.25 0 0 1 5.5 1.75h5A1.25 1.25 0 0 1 11.75 3v.45a1.25 1.25 0 0 1-.48.98L10.2 5.27v1.1l1.93 1.93a.75.75 0 0 1-.33 1.26l-3.05.76v3.93a.75.75 0 0 1-1.5 0v-3.93l-3.05-.76a.75.75 0 0 1-.33-1.26L5.8 6.37v-1.1L4.73 4.43a1.25 1.25 0 0 1-.48-.98z"
    />
  </Icon>
);

const SoundOnIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M2 6h3l4-3.5v11L5 10H2z" />
    <path d="M11 5.5a4 4 0 010 5" />
    <path d="M13 3.5a7 7 0 010 9" />
  </Icon>
);

const SoundOffIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M2 6h3l4-3.5v11L5 10H2z" />
    <path d="M11 6l4 4M15 6l-4 4" />
  </Icon>
);

const RepeatIcon = (props: IconProps) => (
  <Icon {...props}>
    <circle cx="5.3" cy="8" r="2.8" />
    <circle cx="10.7" cy="8" r="2.8" />
  </Icon>
);

const InfoIcon = (props: IconProps) => (
  <Icon {...props}>
    <circle cx="8" cy="8" r="6" />
    <path d="M8 7.3v4M8 5.1v.01" />
  </Icon>
);

const PlugIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M6 2v3M10 2v3" />
    <path d="M4 5h8v3a4 4 0 0 1-8 0V5z" />
    <path d="M8 12v2.5" />
  </Icon>
);

// Brain outline drawn on a 24-unit grid (geometry from the Lucide "brain" icon, ISC license).
const BrainIcon = (props: IconProps) => (
  <Icon viewBox="0 0 24 24" strokeWidth={1.8} {...props}>
    <path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z" />
    <path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.77 4 4 0 0 1-.556 6.588A4 4 0 1 1 12 18Z" />
    <path d="M15 13a4.5 4.5 0 0 1-3-4 4.5 4.5 0 0 1-3 4" />
    <path d="M17.599 6.5a3 3 0 0 0 .399-1.375" />
    <path d="M6.003 5.125A3 3 0 0 0 6.401 6.5" />
    <path d="M3.477 10.896a4 4 0 0 1 .585-.396" />
    <path d="M19.938 10.5a4 4 0 0 1 .585.396" />
    <path d="M6 18a4 4 0 0 1-1.967-.516" />
    <path d="M19.967 17.484A4 4 0 0 1 18 18" />
  </Icon>
);

const SpinnerIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M8 2a6 6 0 1 0 6 6" />
  </Icon>
);

// Lucide "paintbrush" geometry (ISC license) on a 24-unit grid: a handle, a ferrule and
// bristles (without the stock icon's line across them). The stroke is 2.7 so it renders at
// the same 1.8px as the icons drawn on the 16-unit grid (1.8 x 24/16).
const PaintbrushIcon = (props: IconProps) => (
  <Icon viewBox="0 0 24 24" strokeWidth={2.7} {...props}>
    <path d="M18.376 2.622a1 1 0 1 1 3.002 3.002L17.36 9.643a.5.5 0 0 0 0 .707l.944.944a2.41 2.41 0 0 1 0 3.408l-.944.944a.5.5 0 0 1-.707 0L8.354 7.348a.5.5 0 0 1 0-.707l.944-.944a2.41 2.41 0 0 1 3.408 0l.944.944a.5.5 0 0 0 .707 0z" />
    <path d="M9 8c-1.804 2.71-3.97 3.46-6.583 3.948a.507.507 0 0 0-.302.819l7.32 8.883a1 1 0 0 0 1.185.204C12.735 20.405 16 16.792 16 15" />
  </Icon>
);

// Lucide "settings" (gear) geometry (ISC license) on a 24-unit grid. The stroke is 2.7 so it
// renders at the same 1.8px as the icons drawn on the 16-unit grid (1.8 x 24/16).
const SettingsIcon = (props: IconProps) => (
  <Icon viewBox="0 0 24 24" strokeWidth={2.7} {...props}>
    <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
    <circle cx="12" cy="12" r="3" />
  </Icon>
);

// Filled crescent: the dark-mode toggle shown while the theme is light.
const MoonIcon = (props: IconProps) => (
  <Icon fill="currentColor" strokeWidth={1.2} {...props}>
    <path d="M13.5 9.6A5.7 5.7 0 0 1 6.4 2.5a5.7 5.7 0 1 0 7.1 7.1z" />
  </Icon>
);

// The light-mode toggle shown while the theme is dark: a filled disc with rays.
const SunIcon = (props: IconProps) => (
  <Icon {...props}>
    <circle cx="8" cy="8" r="2.6" fill="currentColor" />
    <path d="M8 1.6v1.4M8 13v1.4M1.6 8H3M13 8h1.4M3.5 3.5l1 1M11.5 11.5l1 1M3.5 12.5l1-1M11.5 4.5l1-1" />
  </Icon>
);

const UndoIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M5.5 3L2.5 6l3 3" />
    <path d="M2.5 6H10a3.5 3.5 0 0 1 0 7H6" />
  </Icon>
);

const CalendarIcon = (props: IconProps) => (
  <Icon {...props}>
    <rect x="2" y="3" width="12" height="11" rx="1.5" />
    <path d="M2 6.5h12" />
    <path d="M5.5 1.5v3M10.5 1.5v3" />
  </Icon>
);

const DownloadIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M8 2v8M4.5 6.5L8 10l3.5-3.5" />
    <path d="M2.5 11v1.5a1 1 0 0 0 1 1h9a1 1 0 0 0 1-1V11" />
  </Icon>
);

const SignOutIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M6 3H4a1 1 0 00-1 1v8a1 1 0 001 1h2" />
    <path d="M10 11l3-3-3-3" />
    <path d="M6 8h7" />
  </Icon>
);

const AnalyticsIcon = (props: IconProps) => (
  <Icon {...props}>
    <path d="M3 13.5V8M8 13.5V3M13 13.5V6" />
  </Icon>
);

type GoogleLogoProps = { size?: number };

const GoogleLogoIcon = ({ size = 18 }: GoogleLogoProps) => (
  <svg width={size} height={size} viewBox="0 0 18 18" xmlns="http://www.w3.org/2000/svg">
    <path d="M17.64 9.2c0-.637-.057-1.251-.164-1.84H9v3.481h4.844c-.209 1.125-.843 2.078-1.796 2.716v2.259h2.908c1.702-1.567 2.684-3.875 2.684-6.615z" fill="#4285F4"/>
    <path d="M9 18c2.43 0 4.467-.806 5.956-2.184l-2.908-2.259c-.806.54-1.837.86-3.048.86-2.344 0-4.328-1.584-5.036-3.711H.957v2.332A8.997 8.997 0 009 18z" fill="#34A853"/>
    <path d="M3.964 10.706A5.41 5.41 0 013.682 9c0-.593.102-1.17.282-1.706V4.962H.957A8.996 8.996 0 000 9c0 1.452.348 2.827.957 4.038l3.007-2.332z" fill="#FBBC05"/>
    <path d="M9 3.58c1.321 0 2.508.454 3.44 1.345l2.582-2.58C13.463.891 11.426 0 9 0A8.997 8.997 0 00.957 4.962L3.964 7.294C4.672 5.163 6.656 3.58 9 3.58z" fill="#EA4335"/>
  </svg>
);

export {
  CheckIcon,
  DeleteIcon,
  ContinueIcon,
  SkipIcon,
  ArrowLeftIcon,
  ArrowRightIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  PlusIcon,
  EditIcon,
  DuplicateIcon,
  MoveIcon,
  LayersIcon,
  MenuIcon,
  NoteIcon,
  InfoIcon,
  PinIcon,
  PinFilledIcon,
  SoundOnIcon,
  SoundOffIcon,
  RepeatIcon,
  DownloadIcon,
  SignOutIcon,
  GoogleLogoIcon,
  CalendarIcon,
  PlugIcon,
  BrainIcon,
  PaintbrushIcon,
  SettingsIcon,
  MoonIcon,
  SunIcon,
  UndoIcon,
  SpinnerIcon,
  AnalyticsIcon,
  ChevronDownIcon,
};
