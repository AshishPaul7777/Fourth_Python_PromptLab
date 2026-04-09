# Code Review Checklist

## Structure

- Is business logic separated from Streamlit UI code?
- Are configuration values loaded from environment variables instead of hard-coded?
- Are database responsibilities isolated to one module?
- Are prompt templates centralized and easy to update?

## Naming

- Do files and folders reflect their responsibility clearly?
- Are function names action-oriented and precise?
- Are variables descriptive without becoming overly long?
- Do database table names match the business concept they store?

## Error Handling

- Are empty inputs validated before calling the API?
- Are API timeout errors handled with clear user-facing messages?
- Are missing FAQ files and empty FAQ files handled safely?
- Are fallback paths defined for unsupported or unknown answers?
