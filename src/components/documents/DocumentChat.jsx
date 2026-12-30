import { useState } from 'react';
import { MessageSquare, Send } from 'lucide-react';
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Input } from '@/components/ui';

export default function DocumentChat({
  document,
  interactions = [],
  onAsk,
  busy = false,
}) {
  const [question, setQuestion] = useState('');
  const [localError, setLocalError] = useState('');
  const isReady = document?.processing_status === 'completed';

  const qaHistory = interactions.filter((item) => item.operation_type === 'ask');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLocalError('');
    if (question.trim().length < 3) {
      setLocalError('Enter a question of at least 3 characters.');
      return;
    }
    const q = question.trim();
    try {
      await onAsk(q);
      setQuestion('');
    } catch {
      // Error surfaced via parent banner
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Grounded Document Q&amp;A</CardTitle>
        <CardDescription>
          Ask questions strictly scoped to <strong>{document?.title}</strong>. Answers cite retrieved
          chunks/pages and explicitly state when information is not found in this document.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
          <Input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about this document (e.g., What is the payment deadline?)"
            aria-label="Ask a question about this document"
            className="min-w-[240px] flex-1"
            disabled={!isReady || busy}
          />
          <Button
            type="submit"
            variant="primary"
            size="sm"
            loading={busy}
            disabled={!isReady || question.trim().length < 3}
            leftIcon={<Send className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Ask
          </Button>
        </form>
        {localError && (
          <p role="alert" className="text-xs font-medium text-[var(--color-error-text)]">
            {localError}
          </p>
        )}

        {!qaHistory.length ? (
          <EmptyState
            icon={MessageSquare}
            title="No questions asked yet"
            description="Only retrieved passages from this specific document are sent to Gemini."
          />
        ) : (
          <div className="space-y-3">
            {qaHistory.map((item) => {
              const res = item.result_payload || {};
              return (
                <div
                  key={item.id}
                  className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold text-[var(--color-text)]">Q: {res.question || 'Question'}</p>
                    <Badge variant={res.found_in_document ? 'success' : 'warning'}>
                      {res.found_in_document ? 'Grounded in Document' : 'Not Found in Document'}
                    </Badge>
                  </div>
                  <p className="whitespace-pre-wrap text-sm text-[var(--color-text-secondary)]">
                    {res.answer}
                  </p>
                  {(res.citations || []).length > 0 && (
                    <div className="space-y-1 border-t border-[var(--color-border)] pt-2">
                      <p className="font-medium text-[var(--color-text-muted)]">Source References:</p>
                      {res.citations.map((cit, cIdx) => (
                        <p key={cIdx} className="text-[11px] text-[var(--color-text-muted)]">
                          Chunk #{cit.chunk_index}
                          {cit.page_number ? ` · Page ${cit.page_number}` : ''}
                          {cit.section_title ? ` · ${cit.section_title}` : ''}
                          {cit.quote ? ` — “${cit.quote}”` : ''}
                        </p>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
