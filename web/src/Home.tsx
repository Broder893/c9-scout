import type { TeamRow } from './api'
import { teamHref } from './route'

const day = (d: string) => new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })

function TeamCard({ t }: { t: TeamRow }) {
  return (
    <a className="team-card" href={teamHref(t.team_id)}>
      <strong>{t.name}</strong>
      <span>{t.maps} maps, last {day(t.last_played)}</span>
    </a>
  )
}

/** Landing page: start from Cloud9, jump to a recent opponent, and learn how every number is read. */
export default function Home({ teams, error }: { teams: TeamRow[] | null; error: string | null }) {
  const own = (teams ?? []).filter(t => t.name.startsWith('Cloud9')).sort((a, b) => b.maps - a.maps)
  const recent = (c: 'VCT' | 'GC') => (teams ?? []).filter(t => t.circuit === c && !t.name.startsWith('Cloud9') && t.maps >= 10).slice(0, 6)
  return (
    <div className="home">
      <header className="hero">
        <h1>Scout an opponent</h1>
        <p>Every habit of every VCT and Game Changers team, map by map, measured against the rest of the league.
          Pick a team, open a map, print the brief for the players.</p>
        {error && <p className="note">Can't reach the local API. Start it with <code>python run.py</code>.</p>}
      </header>

      {own.length > 0 && (
        <section className="home-own" aria-labelledby="own-h">
          <h2 id="own-h">Start with us</h2>
          <div className="own-cards">
            {own.map(t => (
              <a key={t.team_id} className="own-card" href={teamHref(t.team_id)}>
                <span className="own-label">{t.circuit === 'GC' ? 'Game Changers' : 'VCT'}</span>
                <strong>{t.name}</strong>
                <span>What opponents can read about us, on {t.maps} maps</span>
              </a>
            ))}
          </div>
        </section>
      )}

      {teams && (
        <section className="home-recent" aria-labelledby="recent-h">
          <h2 id="recent-h">Recently active opponents</h2>
          <div className="recent-cols">
            <div><h3>VCT</h3><div className="team-cards">{recent('VCT').map(t => <TeamCard key={t.team_id} t={t} />)}</div></div>
            <div><h3>Game Changers</h3><div className="team-cards">{recent('GC').map(t => <TeamCard key={t.team_id} t={t} />)}</div></div>
          </div>
          <p className="note">{teams.length} teams in the data. Press <kbd>/</kbd> to search any of them.</p>
        </section>
      )}

      <section className="how" aria-labelledby="how-h">
        <h2 id="how-h">How to read a number</h2>
        <div className="how-demo">
          <div className="how-row">
            <div className="t-num">21%</div>
            <div className="how-body">
              <p className="t-text">They hold an Operator in 21% of attack rounds.</p>
              <p className="t-evidence">30 of 144 rounds, league 6%.</p>
              <div className="t-scale how-scale" aria-hidden="true">
                <div className="t-ci" style={{ left: '15%', width: '13%' }} />
                <div className="t-them" style={{ left: '21%' }} />
                <div className="t-league" style={{ left: '6%' }} />
              </div>
              <div className="how-keys">
                <span><i className="k-them" />Their rate</span>
                <span><i className="k-league" />Every other team on this map</span>
                <span><i className="k-ci" />Where their true rate probably sits (95%)</span>
              </div>
            </div>
            <span className="strength s-strong up">Above league</span>
          </div>
        </div>
        <dl className="verdicts">
          <div><dt><span className="strength s-strong up">Above league</span></dt><dd>30+ rounds and the league is outside their range. A habit to plan around.</dd></div>
          <div><dt><span className="strength s-medium up">Leans above</span></dt><dd>Points the same way with fewer rounds. Worth watching on VOD.</dd></div>
          <div><dt><span className="strength s-typical">Typical</span></dt><dd>Enough rounds, and they play it like everyone else.</dd></div>
          <div><dt><span className="strength s-weak">Too close to call</span></dt><dd>Not enough evidence either way.</dd></div>
        </dl>
      </section>
    </div>
  )
}
