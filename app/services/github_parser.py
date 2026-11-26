"""GitHub repository parser service.

Extracts repository metadata and README documentation via GitHub REST API,
sanitizes markdown content, and derives high-level architectural highlights.
"""

import base64
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger("repocast.github_parser")


class GitHubParserError(Exception):
    """Exception raised for GitHub API fetching or URL parsing failures."""
    pass


class RepoAnalysisResult(BaseModel):
    """Normalized repository metadata and extracted architectural highlights."""

    owner: str
    repo: str
    full_name: str
    description: Optional[str] = None
    primary_language: Optional[str] = None
    topics: List[str] = Field(default_factory=list)
    stars_count: int = 0
    forks_count: int = 0
    default_branch: str = "main"
    readme_raw: str = ""
    architectural_highlights: str = ""
    tech_stack_detected: List[str] = Field(default_factory=list)


def parse_github_url(url: str) -> Tuple[str, str]:
    """Parse a GitHub repository URL or SSH string into (owner, repo).
    
    Supported formats:
    - https://github.com/owner/repo
    - https://github.com/owner/repo.git
    - git@github.com:owner/repo.git
    - owner/repo
    """
    if not url or not url.strip():
        raise GitHubParserError("Repository URL cannot be empty.")

    clean_url = url.strip()

    # SSH pattern: git@github.com:owner/repo.git
    ssh_match = re.match(r"^git@github\.com:([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", clean_url)
    if ssh_match:
        return ssh_match.group(1), ssh_match.group(2)

    # HTTP(S) pattern: https://github.com/owner/repo
    https_match = re.match(r"^https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", clean_url)
    if https_match:
        return https_match.group(1), https_match.group(2)

    # Short format: owner/repo
    short_match = re.match(r"^([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", clean_url)
    if short_match:
        return short_match.group(1), short_match.group(2)

    raise GitHubParserError(
        f"Invalid GitHub URL format: '{url}'. Expected format: https://github.com/owner/repo"
    )


class GitHubParser:
    """Async client for fetching and parsing repository architecture from GitHub."""

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout

    async def fetch_repository(
        self,
        repo_url: str,
        token: Optional[str] = None,
    ) -> RepoAnalysisResult:
        """Fetch repository metadata and README, returning a structured analysis result."""
        owner, repo = parse_github_url(repo_url)
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "repo-cast-engine/0.1.0",
        }
        if token and token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"

        async with httpx.AsyncClient(timeout=self.timeout, headers=headers) as client:
            meta = await self._fetch_repo_metadata(client, owner, repo)
            readme = await self._fetch_repo_readme(client, owner, repo, meta.get("default_branch", "main"))

        highlights, tech_stack = self._extract_architectural_highlights(meta, readme)

        return RepoAnalysisResult(
            owner=owner,
            repo=repo,
            full_name=f"{owner}/{repo}",
            description=meta.get("description"),
            primary_language=meta.get("language"),
            topics=meta.get("topics", []),
            stars_count=meta.get("stargazers_count", 0),
            forks_count=meta.get("forks_count", 0),
            default_branch=meta.get("default_branch", "main"),
            readme_raw=readme,
            architectural_highlights=highlights,
            tech_stack_detected=tech_stack,
        )

    async def _fetch_repo_metadata(
        self, client: httpx.AsyncClient, owner: str, repo: str
    ) -> Dict[str, Any]:
        """Fetch metadata from GitHub API."""
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        try:
            resp = await client.get(api_url)
            if resp.status_code == 404:
                raise GitHubParserError(f"GitHub repository '{owner}/{repo}' not found or is private.")
            if resp.status_code == 403:
                raise GitHubParserError("GitHub API rate limit exceeded or access forbidden. Pass a GitHub token via BYOK.")
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as exc:
            raise GitHubParserError(f"GitHub API error ({exc.response.status_code}): {exc.response.text}") from exc
        except httpx.RequestError as exc:
            raise GitHubParserError(f"Network error communicating with GitHub API: {str(exc)}") from exc

    async def _fetch_repo_readme(
        self, client: httpx.AsyncClient, owner: str, repo: str, default_branch: str
    ) -> str:
        """Fetch raw README content with fallback to GitHub API."""
        # Fast path: raw.githubusercontent.com
        raw_candidates = [
            f"https://raw.githubusercontent.com/{owner}/{repo}/{default_branch}/README.md",
            f"https://raw.githubusercontent.com/{owner}/{repo}/main/README.md",
            f"https://raw.githubusercontent.com/{owner}/{repo}/master/README.md",
        ]
        for raw_url in raw_candidates:
            try:
                resp = await client.get(raw_url)
                if resp.status_code == 200 and resp.text.strip():
                    return resp.text
            except Exception:
                continue

        # Fallback: GitHub API readme endpoint
        api_readme = f"https://api.github.com/repos/{owner}/{repo}/readme"
        try:
            resp = await client.get(api_readme)
            if resp.status_code == 200:
                data = resp.json()
                content_b64 = data.get("content", "")
                if content_b64:
                    return base64.b64decode(content_b64).decode("utf-8", errors="replace")
        except Exception as exc:
            logger.warning("Could not fetch README via GitHub API: %s", str(exc))

        return ""

    def _extract_architectural_highlights(
        self, meta: Dict[str, Any], readme: str
    ) -> Tuple[str, List[str]]:
        """Sanitize README markdown and extract architectural components & tech stack."""
        if not readme:
            desc = meta.get("description", "No description provided.")
            lang = meta.get("language", "Unknown")
            return f"Repository: {meta.get('full_name')}\nDescription: {desc}\nLanguage: {lang}", [lang] if lang else []

        # Remove image and badge markdown tags: ![...](...) and HTML tags
        clean = re.sub(r"!\[.*?\]\(.*?\)", "", readme)
        clean = re.sub(r"<[^>]+>", "", clean)

        # Detect tech stack from keywords
        known_techs = [
            "Python", "FastAPI", "Docker", "Kubernetes", "PyTorch", "TensorFlow",
            "TypeScript", "React", "Next.js", "Node.js", "Vue", "Go", "Rust",
            "PostgreSQL", "Redis", "FFmpeg", "Wav2Lip", "Gemini", "OpenAI"
        ]
        detected = []
        if meta.get("language") and meta.get("language") in known_techs:
            detected.append(meta.get("language"))
        for topic in meta.get("topics", []):
            for tech in known_techs:
                if tech.lower() == topic.lower() and tech not in detected:
                    detected.append(tech)
        for tech in known_techs:
            if re.search(r"\b" + re.escape(tech) + r"\b", clean, re.IGNORECASE) and tech not in detected:
                detected.append(tech)

        # Extract first 4000 characters of clean content for LLM ingestion
        lines = [line.strip() for line in clean.splitlines() if line.strip()]
        compacted = "\n".join(lines[:120])
        return compacted[:4000], detected
