const ARTICLE_KEY = "fact_checking_app_article";
const TITLE_KEY = "fact_checking_app_article_title";
const EXECUTION_KEY = "fact_checking_app_execution_id";

export function saveArticleForRun(title: string, body: string): void {
  if (typeof window === "undefined") return;
  sessionStorage.setItem(ARTICLE_KEY, body);
  sessionStorage.setItem(TITLE_KEY, title);
}

export function loadArticleFromSession(): { title: string; body: string } | null {
  if (typeof window === "undefined") return null;
  const body = sessionStorage.getItem(ARTICLE_KEY);
  if (!body) return null;
  return {
    title: sessionStorage.getItem(TITLE_KEY) ?? "Untitled article",
    body,
  };
}

export function clearArticleSession(): void {
  if (typeof window === "undefined") return;
  sessionStorage.removeItem(ARTICLE_KEY);
  sessionStorage.removeItem(TITLE_KEY);
  sessionStorage.removeItem(EXECUTION_KEY);
}

export function saveExecutionId(executionId: string): void {
  if (typeof window === "undefined") return;
  sessionStorage.setItem(EXECUTION_KEY, executionId);
}

export function loadExecutionId(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(EXECUTION_KEY);
}