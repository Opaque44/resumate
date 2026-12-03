const SUGGESTED_QUESTIONS = [
  "What are my strongest skills?",
  "Summarize my work experience.",
  "Explain my projects.",
  "What information is missing from my resume?",
];

export default function SuggestedQuestions({ onSelectQuestion, disabled }) {
  return (
    <div className="suggested-questions" aria-label="Suggested questions">
      <span className="suggested-label">Try asking:</span>
      <div className="suggested-list">
        {SUGGESTED_QUESTIONS.map((question) => (
          <button
            key={question}
            type="button"
            className="suggested-chip"
            disabled={disabled}
            onClick={() => onSelectQuestion(question)}
          >
            {question}
          </button>
        ))}
      </div>
    </div>
  );
}
