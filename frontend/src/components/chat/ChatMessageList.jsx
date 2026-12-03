import { useEffect, useRef } from "react";
import { MessageSquareIcon } from "../Icons";

export default function ChatMessageList({ messages, isLoading, filename }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, isLoading]);

  return (
    <div className="chat-thread" aria-live="polite">
      {messages.length === 0 && !isLoading ? (
        <div className="chat-empty-state">
          <span className="section-icon" aria-hidden="true">
            <MessageSquareIcon size={22} />
          </span>
          <h2>Ask anything about {filename || "your resume"}</h2>
          <p>
            ResuMate answers strictly from your uploaded resume and tells you
            honestly if a detail is missing.
          </p>
        </div>
      ) : (
        <ul className="chat-message-list">
          {messages.map((message) => {
            const isUser = message.role === "user";
            return (
              <li
                key={message.id}
                className={`chat-row ${isUser ? "chat-row-user" : "chat-row-assistant"}`}
              >
                <div
                  className={`chat-bubble ${
                    isUser ? "chat-bubble-user" : "chat-bubble-assistant"
                  }`}
                >
                  <span className="chat-sender">
                    {isUser ? "You" : "ResuMate AI"}
                  </span>
                  <p className="chat-text">{message.content}</p>
                </div>
              </li>
            );
          })}

          {isLoading && (
            <li className="chat-row chat-row-assistant">
              <div className="chat-bubble chat-bubble-assistant chat-bubble-loading">
                <span className="chat-sender">ResuMate AI</span>
                <div className="chat-loading-inline">
                  <span className="spinner spinner-sm" aria-hidden="true" />
                  <span>Thinking based on your resume...</span>
                </div>
              </div>
            </li>
          )}
        </ul>
      )}
      <div ref={bottomRef} />
    </div>
  );
}
