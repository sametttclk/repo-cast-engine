"""Unit tests for GitHub URL parsing and repository analysis."""

import pytest
from app.services.github_parser import GitHubParser, GitHubParserError, parse_github_url


def test_parse_github_url_valid_formats():
    """Verify parser extracts (owner, repo) from standard GitHub URLs."""
    urls = [
        ("https://github.com/sametttclk/repo-cast-engine", ("sametttclk", "repo-cast-engine")),
        ("https://github.com/sametttclk/repo-cast-engine.git", ("sametttclk", "repo-cast-engine")),
        ("http://github.com/fastapi/fastapi/", ("fastapi", "fastapi")),
        ("git@github.com:openai/whisper.git", ("openai", "whisper")),
        ("psf/black", ("psf", "black")),
    ]
    for url, expected in urls:
        assert parse_github_url(url) == expected


def test_parse_github_url_invalid_format():
    """Verify invalid repository URLs raise GitHubParserError."""
    invalid_urls = [
        "",
        "   ",
        "https://gitlab.com/owner/repo",
        "https://github.com/",
        "justastringwithoutslash",
    ]
    for url in invalid_urls:
        with pytest.raises(GitHubParserError):
            parse_github_url(url)


def test_extract_architectural_highlights():
    """Verify README sanitizer strips badges, HTML, and extracts keywords."""
    parser = GitHubParser()
    meta = {
        "full_name": "example/project",
        "language": "Python",
        "topics": ["fastapi", "docker"],
        "description": "A high-performance pipeline.",
    }
    sample_readme = """
    # Example Project [![Build Status](https://img.shields.io/badge/build-passing-brightgreen)]()
    <div align="center"><img src="logo.png" /></div>
    
    ## Overview
    This project is built using Python, FastAPI, and Docker.
    It integrates Redis and FFmpeg for video processing.
    """
    highlights, tech_stack = parser._extract_architectural_highlights(meta, sample_readme)

    assert "Build Status" not in highlights
    assert "<img" not in highlights
    assert "Python" in tech_stack
    assert "FastAPI" in tech_stack
    assert "Docker" in tech_stack
