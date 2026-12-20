const suggestions = [
  { title: "Learn something", description: "Understand a new topic", prompt: "Explain how artificial intelligence works." },
  { title: "Write something", description: "Create and improve content", prompt: "Help me write a professional document." },
  { title: "Explore coding", description: "Learn software development", prompt: "Help me understand programming." },
  { title: "Solve a problem", description: "Think through an idea", prompt: "Help me solve a difficult problem." }
];

export default function WelcomeScreen({ onChooseSuggestion, stagingMode = false }) {
  return (
    <div className="welcome-screen">
      <div className="welcome-logo">L</div>
      <h1>{stagingMode ? "Test experimental LoeLM" : "What can I help you with?"}</h1>
      <p>{stagingMode ? "Prompts are sent to the live model API. Expect raw, unreliable output; conversations are temporary." : "Welcome to LoeChat. Your own AI experience is taking shape."}</p>
      <div className="suggestion-grid">
        {suggestions.map(item => (
          <button key={item.title} onClick={() => onChooseSuggestion(item.prompt)}>
            <strong>{item.title}</strong><span>{item.description}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
