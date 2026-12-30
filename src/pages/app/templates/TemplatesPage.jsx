import TemplateLibrary from '@/components/templates/TemplateLibrary';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

const SECTION_TITLES = {
  all: 'Email Templates',
  saved: 'Saved Templates',
  categories: 'Template Categories',
};

export default function TemplatesPage({ section = 'all' }) {
  useDocumentTitle(SECTION_TITLES[section] || 'Email Templates');
  return <TemplateLibrary key={section} section={section} />;
}
