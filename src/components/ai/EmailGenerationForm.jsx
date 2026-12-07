import { Sparkles } from 'lucide-react';
import { Button } from '@/components/ui';
import EmailPurposeSelector from '@/components/ai/EmailPurposeSelector';
import EmailContextForm from '@/components/ai/EmailContextForm';
import PersonalizationForm from '@/components/ai/PersonalizationForm';
import GenerationOptions from '@/components/ai/GenerationOptions';
import { getCategoryById } from '@/constants/emailGenerationCategories';

/**
 * Structured Phase 10 AI email generation form combining category selection,
 * brief/context inputs, opt-in personalization controls, and generation options.
 */
export default function EmailGenerationForm({
  values,
  onChange,
  profileDefaults,
  profileOptIn,
  onToggleProfileField,
  payloadPreview,
  validationError = '',
  isGenerating = false,
  onSubmit,
}) {
  const activeCategory = getCategoryById(values.category);

  const handleFormSubmit = (event) => {
    event.preventDefault();
    onSubmit?.();
  };

  return (
    <form onSubmit={handleFormSubmit} className="space-y-5" noValidate>
      <EmailPurposeSelector
        selectedGroup={values.categoryGroup}
        onSelectGroup={(groupId) => onChange('categoryGroup', groupId)}
        selectedCategory={values.category}
        onSelectCategory={(categoryId) => onChange('category', categoryId)}
        disabled={isGenerating}
      />

      <EmailContextForm
        values={values}
        onChange={onChange}
        examplePurpose={activeCategory.examplePurpose}
        validationError={validationError}
        disabled={isGenerating}
      />

      <PersonalizationForm
        values={values}
        onChange={onChange}
        profileDefaults={profileDefaults}
        profileOptIn={profileOptIn}
        onToggleProfileField={onToggleProfileField}
        payloadPreview={payloadPreview}
        disabled={isGenerating}
      />

      <GenerationOptions
        communicationStyle={values.communicationStyle}
        onChangeStyle={(style) => onChange('communicationStyle', style)}
        variationCount={values.variationCount}
        onChangeVariationCount={(count) => onChange('variationCount', count)}
        disabled={isGenerating}
      />

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-neutral-200 pt-4">
        <p className="text-xs text-neutral-500">
          Generates email body content only via server-side Gemini. Review before inserting into any draft.
        </p>
        <Button
          type="submit"
          variant="primary"
          size="md"
          leftIcon={<Sparkles className="h-4 w-4" />}
          loading={isGenerating}
        >
          {isGenerating ? 'Generating email...' : 'Generate Email'}
        </Button>
      </div>
    </form>
  );
}
