const USERNAME = 'AmirNaderi1997';
const CACHE_KEY = 'gh-stats';
const CACHE_TTL = 5 * 60 * 1000;

export type Repo = {
  name: string;
  description: string | null;
  language: string | null;
  stargazers_count: number;
  html_url: string;
  fork: boolean;
  updated_at: string;
};

export type GitHubData = {
  repos: Repo[];
  languages: Record<string, number>;
  totalStars: number;
  events: { id: string; type: string; repo: string; created_at: string }[];
  fetchedAt: number;
};

export async function fetchGitHubData(): Promise<GitHubData> {
  try {
    const cached = sessionStorage.getItem(CACHE_KEY);
    if (cached) {
      const data: GitHubData = JSON.parse(cached);
      if (Date.now() - data.fetchedAt < CACHE_TTL) return data;
    }
  } catch {
    /* sessionStorage unavailable */
  }

  const repos: Repo[] = [];
  for (let page = 1; ; page++) {
    const res = await fetch(
      `https://api.github.com/users/${USERNAME}/repos?per_page=100&sort=updated&page=${page}`,
    );
    if (res.status === 403 || res.status === 429)
      throw new Error('GitHub API rate limit reached. Try again later.');
    if (!res.ok) throw new Error(`GitHub API error: ${res.status}`);
    const batch: Repo[] = await res.json();
    repos.push(...batch);
    if (batch.length < 100) break;
  }
  let events: GitHubData['events'] = [];
  try {
    const res = await fetch(
      `https://api.github.com/users/${USERNAME}/events/public?per_page=10`,
    );
    if (res.ok) {
      const raw: {
        id: string;
        type: string;
        repo: { name: string };
        created_at: string;
      }[] = await res.json();
      events = raw.map((event) => ({
        id: event.id,
        type: event.type,
        repo: event.repo.name,
        created_at: event.created_at,
      }));
    }
  } catch {
    // Repository stats remain available when the optional activity feed fails.
  }
  const languages: Record<string, number> = {};
  let totalStars = 0;

  for (const repo of repos) {
    if (repo.language) {
      languages[repo.language] = (languages[repo.language] ?? 0) + 1;
    }
    totalStars += repo.stargazers_count;
  }

  const data: GitHubData = {
    repos,
    languages,
    totalStars,
    events,
    fetchedAt: Date.now(),
  };

  try {
    sessionStorage.setItem(CACHE_KEY, JSON.stringify(data));
  } catch {
    /* quota or unavailable */
  }

  return data;
}
