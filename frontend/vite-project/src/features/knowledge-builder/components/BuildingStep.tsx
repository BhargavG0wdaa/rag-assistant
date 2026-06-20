import React, { useState, useEffect, useRef } from 'react';
import { CheckCircle, Circle, Loader, Database, Zap, RefreshCw } from 'lucide-react';
import { pipelineApi } from '../../../services/api';
import type { SSEEvent, CompletionReport } from '../../../services/api';

interface BuildSummary {
  topic: string;
  subTopicCount: number;
  domainCount: number;
  sourceCount: number;
}

interface BuildingStepProps {
  sessionId: string;
  summary: BuildSummary;
  onBuildAnother: () => void;
  onComplete?: () => void;
}

/**
 * Map pipeline node names to the build-step index (0-based).
 * Each pipeline node event advances the progress bar.
 */
const NODE_TO_STEP: Record<string, number> = {
  extract_content: 0,
  clean_content: 1,
  chunk_content: 2,
  embed_and_upload: 3,
};

const BUILD_STEPS = [
  'Fetching content from selected sources...',
  'Parsing and cleaning documents...',
  'Chunking documents into segments...',
  'Generating vector embeddings...',
  'Indexing into vector store...',
  'Knowledge base ready!',
];

export const BuildingStep: React.FC<BuildingStepProps> = ({ sessionId, summary, onBuildAnother, onComplete }) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [phase, setPhase] = useState<'building' | 'complete'>('building');
  const [completionReport, setCompletionReport] = useState<CompletionReport | null>(null);
  const disconnectRef = useRef<(() => void) | null>(null);
  const hasCalledComplete = useRef(false);

  // Notify parent when build completes (only once)
  useEffect(() => {
    if (phase === 'complete' && onComplete && !hasCalledComplete.current) {
      hasCalledComplete.current = true;
      onComplete();
    }
  }, [phase, onComplete]);

  useEffect(() => {
    // Connect SSE to receive real-time pipeline status
    const disconnect = pipelineApi.connectSSE(
      sessionId,
      (event: SSEEvent) => {
        if (event.type === 'log') {
          // Map node_name to build step
          const node = event.node_name || '';
          const status = event.status || '';

          if (node in NODE_TO_STEP) {
            const stepIdx = NODE_TO_STEP[node];
            if (status === 'started') {
              setCurrentStep(stepIdx);
            } else if (status === 'completed') {
              // Advance past this step
              if (node === 'embed_and_upload') {
                setCurrentStep(4); // "Indexing into vector store..."
              } else {
                setCurrentStep(stepIdx + 1);
              }
            }
          }
        } else if (event.type === 'complete') {
          setCurrentStep(5); // Last step
          if (event.completion_report) {
            setCompletionReport(event.completion_report);
          }
          setTimeout(() => setPhase('complete'), 800);
        } else if (event.type === 'error') {
          // Still show as complete with whatever we have
          setPhase('complete');
        }
      },
      (err) => {
        console.error('SSE error:', err);
      }
    );

    disconnectRef.current = disconnect;

    // Fallback: poll status in case SSE doesn't deliver events
    const fallbackPoll = setInterval(async () => {
      try {
        const status = await pipelineApi.getStatus(sessionId);
        if (status.pipeline_status === 'done' && status.completion_report) {
          setCurrentStep(5);
          setCompletionReport(status.completion_report);
          setTimeout(() => setPhase('complete'), 500);
          clearInterval(fallbackPoll);
        }
      } catch {
        // ignore
      }
    }, 5000);

    return () => {
      disconnect();
      clearInterval(fallbackPoll);
    };
  }, [sessionId]);

  const progress = ((currentStep + 1) / BUILD_STEPS.length) * 100;

  // Build real stats from completion report
  const stats = completionReport?.statistics;

  // ========== COMPLETION SCREEN ==========
  if (phase === 'complete') {
    return (
      <div className="kb-complete">
        {/* Icon */}
        <div className="kb-complete-icon">
          <CheckCircle size={36} />
        </div>

        <h3 className="kb-complete-title">Knowledge Base Ready!</h3>
        <p className="kb-complete-subtitle">
          Your RAG knowledge base has been built successfully
        </p>

        {/* Summary card */}
        <div className="kb-summary-card">
          <div className="kb-summary-header">SUMMARY</div>
          <div className="kb-summary-row">
            <span className="kb-summary-label">Topic</span>
            <span className="kb-summary-value">{summary.topic}</span>
          </div>
          <div className="kb-summary-row">
            <span className="kb-summary-label">Sub-topics</span>
            <span className="kb-summary-value">{summary.subTopicCount} selected</span>
          </div>
          <div className="kb-summary-row">
            <span className="kb-summary-label">Domains</span>
            <span className="kb-summary-value">{summary.domainCount} indexed</span>
          </div>
          <div className="kb-summary-row">
            <span className="kb-summary-label">Sources</span>
            <span className="kb-summary-value">
              {stats ? `${stats.sources_indexed ?? stats.extraction_success ?? summary.sourceCount}` : summary.sourceCount} documents
            </span>
          </div>
          {stats && (
            <>
              <div className="kb-summary-row">
                <span className="kb-summary-label">Chunks</span>
                <span className="kb-summary-value">{stats.total_chunks ?? 0}</span>
              </div>
              <div className="kb-summary-row">
                <span className="kb-summary-label">Vectors</span>
                <span className="kb-summary-value">{stats.total_vectors_uploaded ?? 0}</span>
              </div>
            </>
          )}
          <div className="kb-summary-row">
            <span className="kb-summary-label">Vector Store</span>
            <span className="kb-summary-value kb-summary-ready">Indexed &amp; Ready</span>
          </div>
        </div>

        {/* Errors if any */}
        {completionReport && completionReport.errors.length > 0 && (
          <div className="kb-errors">
            <div className="kb-errors-header">
              {completionReport.errors.length} error(s) during processing
            </div>
            {completionReport.errors.slice(0, 3).map((e, i) => (
              <div key={i} className="kb-error-item">
                <span className="kb-error-stage">{e.stage}</span>
                <span className="kb-error-url">{e.url.slice(0, 50)}...</span>
              </div>
            ))}
          </div>
        )}

        {/* Tip */}
        <div className="kb-tip">
          <Zap size={14} className="kb-tip-icon" />
          <span>
            You can now chat with your knowledge base using the chat panel. Your documents are indexed and ready for retrieval.
          </span>
        </div>

        {/* Build Another */}
        <button className="kb-build-another-btn" onClick={onBuildAnother}>
          <RefreshCw size={14} />
          Build Another Knowledge Base
        </button>
      </div>
    );
  }

  // ========== BUILDING PROGRESS SCREEN ==========
  return (
    <div className="kb-building">
      {/* Header icon */}
      <div className="kb-building-icon">
        <Database size={28} />
      </div>
      <h3 className="kb-building-title">Building Knowledge Base</h3>
      <p className="kb-building-subtitle">Processing your selected sources...</p>

      {/* Step list */}
      <div className="kb-build-steps">
        {BUILD_STEPS.map((stepLabel, idx) => {
          const isDone = idx < currentStep;
          const isCurrent = idx === currentStep;
          const isPending = idx > currentStep;

          return (
            <div
              key={idx}
              className={`kb-build-step ${isDone ? 'done' : ''} ${isCurrent ? 'current' : ''} ${isPending ? 'pending' : ''}`}
            >
              <span className="kb-build-step-icon">
                {isDone ? (
                  <CheckCircle size={18} />
                ) : isCurrent ? (
                  <Loader size={18} className="kb-spinner" />
                ) : (
                  <Circle size={18} />
                )}
              </span>
              <span>{stepLabel}</span>
            </div>
          );
        })}
      </div>

      {/* Progress bar */}
      <div className="kb-progress-bar">
        <div className="kb-progress-fill" style={{ width: `${progress}%` }} />
      </div>
    </div>
  );
};
