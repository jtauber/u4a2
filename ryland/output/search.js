// U4A2 Search
(function() {
  let searchIndex = null;
  const searchInput = document.getElementById('search');
  const searchResults = document.getElementById('search-results');

  // Load search index
  async function loadIndex() {
    try {
      const response = await fetch(SITE_ROOT + 'search-index.json');
      searchIndex = await response.json();
    } catch (e) {
      console.error('Failed to load search index:', e);
    }
  }

  // Search function
  function search(query) {
    if (!searchIndex || !query.trim()) {
      searchResults.hidden = true;
      return;
    }

    const terms = query.toLowerCase().split(/\s+/).filter(t => t);
    if (terms.length === 0) {
      searchResults.hidden = true;
      return;
    }

    // Score each page
    const results = searchIndex.map(page => {
      const titleLower = page.title.toLowerCase();
      const textLower = page.text.toLowerCase();

      let score = 0;
      for (const term of terms) {
        // Title matches score higher
        if (titleLower.includes(term)) {
          score += 10;
          // Exact title match scores even higher
          if (titleLower === term) {
            score += 20;
          }
        }
        // Text matches
        const textMatches = (textLower.match(new RegExp(term, 'g')) || []).length;
        score += textMatches;
      }

      return { ...page, score };
    });

    // Filter and sort
    const filtered = results
      .filter(r => r.score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, 10);

    // Display results
    if (filtered.length > 0) {
      searchResults.innerHTML = filtered.map(r =>
        `<a href="${SITE_ROOT}${r.url ? r.url + '/' : ''}">${escapeHtml(r.title)}</a>`
      ).join('');
      searchResults.hidden = false;
    } else {
      searchResults.innerHTML = '<div style="padding: 0.5rem 0.75rem; color: var(--text-muted);">No results found</div>';
      searchResults.hidden = false;
    }
  }

  // Escape HTML
  function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  // Event handlers
  searchInput.addEventListener('input', (e) => {
    search(e.target.value);
  });

  searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      searchInput.value = '';
      searchResults.hidden = true;
      searchInput.blur();
    }
  });

  // Global keyboard shortcut
  document.addEventListener('keydown', (e) => {
    // Press / to focus search
    if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
      if (document.activeElement !== searchInput) {
        e.preventDefault();
        searchInput.focus();
      }
    }
  });

  // Close results when clicking outside
  document.addEventListener('click', (e) => {
    if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
      searchResults.hidden = true;
    }
  });

  // Load index on page load
  loadIndex();
})();
