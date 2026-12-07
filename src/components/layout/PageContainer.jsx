import { cn } from '@/utils/cn';

const WIDTH_CLASSES = {
  prose: 'max-w-[var(--container-prose)]',
  settings: 'max-w-[var(--container-settings)]',
  default: 'max-w-[var(--container-default)]',
  wide: 'max-w-[var(--container-wide)]',
  full: 'max-w-full',
};

/**
 * Predictable responsive horizontal container with consistent outer padding.
 */
export default function PageContainer({ size = 'default', className, children, ...rest }) {
  return (
    <div
      className={cn(
        'mg-page-container mx-auto w-full min-w-0',
        WIDTH_CLASSES[size] || WIDTH_CLASSES.default,
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  );
}
