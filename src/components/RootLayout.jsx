import PublicLayout from '@/components/layout/PublicLayout';

/**
 * Preserved Phase 2 layout wrapper forwarding to the upgraded PublicLayout.
 */
export default function RootLayout(props) {
  return <PublicLayout {...props} />;
}
