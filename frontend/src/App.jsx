import './App.css'
import './spinner.css'
import GameCard from './components/GameCard'
import { useState, useEffect } from 'react'
import {
  getGames,
  getGameStats,
  searchGames,
  addGame,
  updateGameStatus,
  updateGameNotes,
  deleteGame
} from './api/games'
import { useAuth } from './context/AuthContext'

function App() {
  const { user, loading, isAuthenticated, login, register, logout } = useAuth()
  const [view, setView] = useState(isAuthenticated ? 'library' : 'login')

  if (loading) {
    return (
      <div className="app">
        <div className="loading-spinner">
          <div className="spinner-icon"></div>
          Loading...
        </div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return (
      <div className="app auth-page">
        <main className="auth-card">
          {view === 'login' ? (
            <LoginForm onLogin={login} onSwitchToRegister={() => setView('register')} />
          ) : (
            <RegisterForm onRegister={register} onSwitchToLogin={() => setView('login')} />
          )}
        </main>
      </div>
    )
  }

  return <Library user={user} onLogout={logout} />
}

function LoginForm({ onLogin, onSwitchToRegister }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await onLogin(email, password)
    } catch (err) {
      setError(err.message || 'Invalid email or password.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form className="auth-form" onSubmit={handleSubmit}>
      <h2>Log in</h2>
      <p className="auth-hint">Welcome back to your game library.</p>

      {error && <p className="auth-error">{error}</p>}

      <label>
        <span className="auth-label">Email</span>
        <input
          type="email"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
          disabled={submitting}
        />
      </label>

      <label>
        <span className="auth-label">Password</span>
        <input
          type="password"
          placeholder="••••••••"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
          disabled={submitting}
        />
      </label>

      <button type="submit" disabled={submitting}>
        {submitting ? 'Logging in...' : 'Log in'}
      </button>

      <p className="auth-switch">
        Don't have an account? <button type="button" onClick={onSwitchToRegister}>Register</button>
      </p>
    </form>
  )
}

function RegisterForm({ onRegister, onSwitchToLogin }) {
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await onRegister({ username, email, password })
    } catch (err) {
      setError(err.message || 'Failed to register.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form className="auth-form" onSubmit={handleSubmit}>
      <h2>Create an account</h2>
      <p className="auth-hint">Start tracking your game backlog.</p>

      {error && <p className="auth-error">{error}</p>}

      <label>
        <span className="auth-label">Username</span>
        <input
          type="text"
          placeholder="gamer123"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          required
          disabled={submitting}
        />
      </label>

      <label>
        <span className="auth-label">Email</span>
        <input
          type="email"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
          disabled={submitting}
        />
      </label>

      <label>
        <span className="auth-label">Password</span>
        <input
          type="password"
          placeholder="••••••••"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
          minLength={8}
          disabled={submitting}
        />
      </label>

      <button type="submit" disabled={submitting}>
        {submitting ? 'Creating account...' : 'Register'}
      </button>

      <p className="auth-switch">
        Already have an account? <button type="button" onClick={onSwitchToLogin}>Log in</button>
      </p>
    </form>
  )
}

function Library({ user, onLogout }) {
  const [games, setGames] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showAddGame, setShowAddGame] = useState(false)
  const [gameQuery, setGameQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchLoading, setSearchLoading] = useState(false)
  const [addError, setAddError] = useState('')
  const [addingGameId, setAddingGameId] = useState(null)
  const [updatingStatusId, setUpdatingStatusId] = useState(null)
  const [updatingNotesId, setUpdatingNotesId] = useState(null)
  const [deletingGameId, setDeletingGameId] = useState(null)

  useEffect(() => {
    async function loadGames() {
      try {
        const [gamesData, statsData] = await Promise.all([
          getGames(),
          getGameStats()
        ])

        setGames(gamesData.games)
        setStats(statsData)
      } catch (err) {
        setError('Failed to load your backlog. Please refresh the page.')
      } finally {
        setLoading(false)
      }
    }

    loadGames()
  }, [])

  const [searchTerm, setSearchTerm] = useState('')
  const [selectedStatus, setSelectedStatus] = useState('All Games')
  const [sortBy, setSortBy] = useState('none')
  const [sortDirection, setSortDirection] = useState('asc')

  async function handleSearchGames() {
    if (!gameQuery.trim()) {
      setAddError('Please enter a game name.')
      return
    }

    setSearchLoading(true)
    setAddError('')
    setSearchResults([])

    try {
      const results = await searchGames(gameQuery)
      setSearchResults(results)
      if (results.length === 0) {
        setAddError('No games found for that search term. Please try a different name.')
      }
    } catch (err) {
      setAddError('Failed to search for games. Please check your connection and try again.')
    } finally {
      setSearchLoading(false)
    }
  }

  async function handleAddGame(game) {
    setAddingGameId(game.rawg_id)
    setAddError('')

    try {
      const newGame = await addGame(game)

      setGames((currentGames) => [
        ...currentGames,
        newGame
      ])

      const updatedStats = await getGameStats()
      setStats(updatedStats)

      setSearchResults((currentResults) =>
        currentResults.filter(
          (result) => result.rawg_id !== game.rawg_id
        )
      )

      // Close the search panel on success
      setShowAddGame(false)
      setGameQuery('')
      setSearchResults([])
    } catch (err) {
      setAddError('Failed to add the game. Please try again.')
    } finally {
      setAddingGameId(null)
    }
  }

  async function handleStatusChange(gameId, status) {
    const previousStatus = games.find((game) => game.id === gameId)?.status

    setUpdatingStatusId(gameId)
    setError('')

    // Update optimistically so the card reflects the choice immediately.
    setGames((currentGames) =>
      currentGames.map((game) =>
        game.id === gameId ? { ...game, status } : game
      )
    )

    try {
      await updateGameStatus(gameId, status)

      const updatedStats = await getGameStats()
      setStats(updatedStats)
    } catch (err) {
      // Roll back the status if the update failed.
      setGames((currentGames) =>
        currentGames.map((game) =>
          game.id === gameId ? { ...game, status: previousStatus } : game
        )
      )
      setError('Failed to update game status. Please try again.')
    } finally {
      setUpdatingStatusId(null)
    }
  }

  async function handleDeleteGame(gameId) {
    const previousGames = games

    setDeletingGameId(gameId)
    setError('')

    // Optimistically remove the game
    setGames((currentGames) => currentGames.filter((game) => game.id !== gameId))

    try {
      await deleteGame(gameId)

      const updatedStats = await getGameStats()
      setStats(updatedStats)
    } catch (err) {
      // Roll back if the delete failed
      setGames(previousGames)
      setError('Failed to delete the game. Please try again.')
    } finally {
      setDeletingGameId(null)
    }
  }

  async function handleNotesChange(gameId, notes) {
    const previousNotes = games.find((game) => game.id === gameId)?.notes

    setUpdatingNotesId(gameId)
    setError('')

    // Update optimistically
    setGames((currentGames) =>
      currentGames.map((game) =>
        game.id === gameId ? { ...game, notes } : game
      )
    )

    try {
      await updateGameNotes(gameId, notes)
    } catch (err) {
      // Roll back on failure
      setGames((currentGames) =>
        currentGames.map((game) =>
          game.id === gameId ? { ...game, notes: previousNotes } : game
        )
      )
      setError('Failed to update notes. Please try again.')
    } finally {
      setUpdatingNotesId(null)
    }
  }

  const filteredGames = games.filter((game) => {
    const matchesSearch = game.name
      .toLowerCase()
      .includes(searchTerm.toLowerCase())

    const matchesStatus =
      selectedStatus === 'All Games' || game.status === selectedStatus

    return matchesSearch && matchesStatus
  })

  const sortedGames = [...filteredGames].sort((a, b) => {
    let aVal, bVal, direction = 1

    switch (sortBy) {
      case 'name-asc':
        aVal = a.name.toLowerCase()
        bVal = b.name.toLowerCase()
        break
      case 'name-desc':
        aVal = a.name.toLowerCase()
        bVal = b.name.toLowerCase()
        direction = -1
        break
      case 'rating-asc':
        aVal = (a.rating ?? 0)
        bVal = (b.rating ?? 0)
        break
      case 'rating-desc':
        aVal = (a.rating ?? 0)
        bVal = (b.rating ?? 0)
        direction = -1
        break
      case 'date-asc':
        aVal = a.released || ''
        bVal = b.released || ''
        break
      case 'date-desc':
        aVal = a.released || ''
        bVal = b.released || ''
        direction = -1
        break
      default:
        return 0
    }

    const comparison = aVal > bVal ? 1 : aVal < bVal ? -1 : 0
    return comparison * direction
  })

  return (
    <div className="app">
      <aside className="sidebar">
        <h2 className="logo">BACKLOG<span>.</span></h2>

        <p className="sidebar-label">MENU</p>

        <nav>
          <a className="nav-link active" href="#">Dashboard</a>
          <a className="nav-link" href="#">My Library</a>
          <a className="nav-link" href="#">Settings</a>
        </nav>

        <div className="sidebar-footer">
          <p>GAME BACKLOG TRACKER</p>
          <span>Built for gamers.</span>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <p className="eyebrow">YOUR PERSONAL GAME LIBRARY</p>
            <h1>Dashboard</h1>
          </div>

          <div className="topbar-user">
            <span className="welcome-name">{user?.username}</span>
            <button className="logout-button" onClick={onLogout}>
              Log out
            </button>
          </div>
        </header>

        <section className="welcome">
          <p className="eyebrow">WELCOME BACK</p>
          <h2>Your next adventure awaits.</h2>
          <p>Keep track of what you're playing and what comes next.</p>
        </section>

        <section className="stats">
          <div className="stat-card">
            <span>Total Games</span>
            <strong>{loading ? '-' : (stats?.total_games ?? 0)}</strong>
          </div>
          <div className="stat-card">
            <span>Playing</span>
            <strong>{loading ? '-' : (stats?.games_by_status?.['Playing'] ?? 0)}</strong>
          </div>
          <div className="stat-card">
            <span>Completed</span>
            <strong>{loading ? '-' : (stats?.games_by_status?.['Completed'] ?? 0)}</strong>
          </div>
          <div className="stat-card">
            <span>Want to Play</span>
            <strong>{loading ? '-' : (stats?.games_by_status?.['Want to Play'] ?? 0)}</strong>
          </div>
        </section>

        <section className="library-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">YOUR COLLECTION</p>
              <h2>Recently Added</h2>
            </div>

            <div className="library-controls">
              <input
                type="text"
                placeholder="Search games..."
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
                disabled={loading || games.length === 0}
              />

              <select
                value={selectedStatus}
                onChange={(event) => setSelectedStatus(event.target.value)}
                disabled={loading || games.length === 0}
              >
                <option value="All Games">All Games</option>
                <option value="Playing">Playing</option>
                <option value="Completed">Completed</option>
                <option value="Want to Play">Want to Play</option>
                <option value="Dropped">Dropped</option>
              </select>

              <select
                value={sortBy}
                onChange={(event) => setSortBy(event.target.value)}
                disabled={loading || games.length === 0}
              >
                <option value="none">Sort by</option>
                <option value="name-asc">Name A–Z</option>
                <option value="name-desc">Name Z–A</option>
                <option value="rating-asc">Rating low–high</option>
                <option value="rating-desc">Rating high–low</option>
                <option value="date-asc">Release date oldest</option>
                <option value="date-desc">Release date newest</option>
              </select>
            </div>
          </div>

          <button
            className="add-game-button"
            onClick={() => {
              setShowAddGame(!showAddGame)
              setAddError('')
              setSearchResults([])
              setGameQuery('')
            }}
            disabled={loading}
          >
            + Add Game
          </button>

          {loading ? (
            <div className="loading-spinner">
              <div className="spinner-icon"></div>
              Loading your backlog...
            </div>
          ) : (
            <>
              {showAddGame && (
                <div className="add-game-panel">
                  <h3>Find a Game</h3>
                  <p>Search RAWG's game database to add a title to your library.</p>

                  <div className="add-game-search">
                    <input
                      type="text"
                      placeholder="Search for a game..."
                      value={gameQuery}
                      onChange={(event) => setGameQuery(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter') {
                          handleSearchGames()
                        }
                      }}
                    />

                    <button
                      onClick={handleSearchGames}
                      disabled={searchLoading}
                    >
                      {searchLoading ? 'Searching...' : 'Search'}
                    </button>
                  </div>

                  {addError && (
                    <p className="add-game-error">{addError}</p>
                  )}

                  <div className="search-results">
                    {searchResults.length > 0 ? (
                      searchResults.map((game) => (
                        <div className="search-result-card" key={game.rawg_id}>
                          {game.image_url ? (
                            <img src={game.image_url} alt={game.name} />
                          ) : (
                            <div className="search-result-placeholder">
                              No artwork
                            </div>
                          )}

                          <div className="search-result-info">
                            <h4>{game.name}</h4>
                            <p>
                              {game.released || 'Release date unknown'}
                              {' · '}
                              ★ {game.rating ?? 'N/A'}
                            </p>
                          </div>

                          <button
                            onClick={() => handleAddGame(game)}
                            disabled={addingGameId === game.rawg_id}
                          >
                            {addingGameId === game.rawg_id ? 'Adding...' : 'Add'}
                          </button>
                        </div>
                      ))
                    ) : gameQuery && !searchLoading ? (
                      <p className="no-results">No matching games were found.</p>
                    ) : null}
                  </div>
                </div>
              )}

              <div className="game-grid">
                {error && (
                  <div className="library-error-container" role="alert">
                    <p className="library-error">{error}</p>
                    <button onClick={() => window.location.reload()}>Retry</button>
                  </div>
                )}

                {games.length === 0 ? (
                  <p className="no-results">Your backlog is empty. Add a game to get started!</p>
                ) : sortedGames.length > 0 ? (
                  sortedGames.map((game) => (
                    <GameCard
                      key={game.id}
                      game={game}
                      updating={updatingStatusId === game.id}
                      updatingNotes={updatingNotesId === game.id}
                      deleting={deletingGameId === game.id}
                      onStatusChange={handleStatusChange}
                      onNotesChange={handleNotesChange}
                      onDelete={handleDeleteGame}
                    />
                  ))
                ) : (
                  <p className="no-results">No games match the selected filters.</p>
                )}
              </div>
            </>
          )}
        </section>
      </main>
    </div>
  )
}

export default App
