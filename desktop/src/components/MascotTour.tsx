import { QubitMascot } from "./QubitMascot";
import type { TourStep } from "../lib/tourSteps";

export interface MascotTourProps {
  isOpen: boolean;
  currentStepIndex: number;
  steps: readonly TourStep[];
  onNext: () => void;
  onBack: () => void;
  onSkip: () => void;
  onFinish: () => void;
  onSelectStep: (index: number) => void;
}

export function MascotTour({
  isOpen,
  currentStepIndex,
  steps,
  onNext,
  onBack,
  onSkip,
  onFinish,
  onSelectStep,
}: MascotTourProps) {
  if (!isOpen || steps.length === 0) {
    return null;
  }

  const safeIndex = Math.max(0, Math.min(currentStepIndex, steps.length - 1));
  const step = steps[safeIndex];
  const isFirst = safeIndex === 0;
  const isLast = safeIndex === steps.length - 1;

  return (
    <div
      className="mascot-tour-layer"
      role="dialog"
      aria-modal="false"
      aria-label="Qubit Interactive Tour"
    >
      <div className="mascot-tour-card">
        <div className="mascot-tour-header">
          <div className="mascot-tour-identity">
            <QubitMascot
              mood={step.mood}
              size={46}
              ariaLabel={`Qubit tour guide (${step.mood})`}
            />
            <div>
              <span className="tour-pill">{step.highlightLabel}</span>
              <h3 className="tour-title">{step.title}</h3>
            </div>
          </div>
          <span className="tour-counter" aria-label="Tour step counter">
            {safeIndex + 1} / {steps.length}
          </span>
        </div>

        <p className="tour-description">{step.description}</p>

        <div className="tour-dots" role="group" aria-label="Tour step navigation">
          {steps.map((item, idx) => (
            <button
              key={item.id}
              type="button"
              className={`tour-dot ${idx === safeIndex ? "active" : ""}`}
              aria-label={`Go to step ${idx + 1}: ${item.title}`}
              aria-current={idx === safeIndex ? "step" : undefined}
              onClick={() => onSelectStep(idx)}
            />
          ))}
        </div>

        <div className="tour-actions">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onSkip}
          >
            Skip Tour
          </button>
          <div className="tour-nav-group">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={isFirst}
              onClick={onBack}
            >
              Back
            </button>
            {isLast ? (
              <button
                type="button"
                className="btn btn-sm"
                onClick={onFinish}
              >
                Finish
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-sm"
                onClick={onNext}
              >
                Next
              </button>
            )}
          </div>
        </div>

        <p className="tour-kbd-hint">
          Press <kbd>Esc</kbd> to close · <kbd>?</kbd> to reopen
        </p>
      </div>
    </div>
  );
}
