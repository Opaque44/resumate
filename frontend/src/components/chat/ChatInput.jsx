import { useState } from "react";
import { SendIcon } from "../Icons";

export default function ChatInput({ onSend, disabled }) {
  const [question, setQuestion] = useState("");

  const submitQuestion = () => {
    const trimmed = question.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setQuestion("");
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    submitQuestion();
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitQuestion();
    }
  };

  return (
    <form className="chat-form" onSubmit={handleSubmit}>
      <label htmlFor="chat-question-input" className="sr-only">
        Ask a question about your resume
      </label>
      <textarea
        id="chat-question-input"
        className="chat-textarea"
        rows={2}
        placeholder="Ask about your skills, projects, experience, or education... (Enter to send, Shift+Enter for a new line)"
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        maxLength={1000}
      />
      <button
        type="submit"
        className="btn btn-primary chat-send-btn"
        disabled={disabled || !question.trim()}
      >
        <SendIcon size={16} />
        <span>{disabled ? "Sending..." : "Send"}</span>
      </button>
    </form>
  );
}
