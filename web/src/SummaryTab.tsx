import { useState } from 'react'
import type { Summary, Tendency } from './api'
import { pct, Pattern } from './mapkit'

const TAB_LABEL = { defense: 'Defense', attack: 'Attack', operator: 'Operator' }

function asRate(t: Tendency) {
  return { k: t.k, n: t.n, rate: t.rate, ci: t.ci, league: t.league, strength: (t.n >= 30 ? 'strong' : 'medium') as 'strong' | 'medium' }
}

function TendencyRow({ t, base, q }: { t: Tendency; base: string; q: string }) {
  return (
    <li className="tendency">
      <div className="t-num">{pct(t.rate)}</div>
      <div className="t-body">
        <p className="t-text">{t.text}.</p>
        <p className="t-evidence">{t.k} of {t.n} rounds, league {pct(t.league)}.{' '}
          <a href={`${base}/${t.tab}${q}`}>See the {TAB_LABEL[t.tab]} tab</a></p>
        <div className="t-scale" aria-hidden="true">
          <div className="t-ci" style={{ left: `${t.ci[0] * 100}%`, width: `${(t.ci[1] - t.ci[0]) * 100}%` }} />
          <div className="t-them" style={{ left: `${t.rate * 100}%` }} />
          <div className="t-league" style={{ left: `${t.league * 100}%` }} />
        </div>
      </div>
      <Pattern r={asRate(t)} />
    </li>
  )
}

export default function SummaryTab({ data, base, q }: { data: Summary; base: string; q: string }) {
  const [more, setMore] = useState(false)
  return (
    <div className="summary">
      <section>
        <h2>What sets them apart</h2>
        <p className="lede">We compared {data.checked} of their numbers on this map with every other {data.circuit === 'GC' ? 'Game Changers' : 'VCT'} team.
          {data.tendencies.length > 0
            ? ` These are the clearest differences: at least 10 rounds, 8 points from the league, and outside the 95% range.`
            : ' None is clearly different from the league with this sample. Try All rounds or All data.'}</p>
        <ol className="tendencies">
          {data.tendencies.map((t, i) => <TendencyRow key={i} t={t} base={base} q={q} />)}
        </ol>
        {data.more.length > 0 && <>
          <button className="more" onClick={() => setMore(!more)}>{more ? 'Hide the others' : `Show ${data.more.length} more differences`}</button>
          {more && <ol className="tendencies more-list">{data.more.map((t, i) => <TendencyRow key={i} t={t} base={base} q={q} />)}</ol>}
        </>}
      </section>

      {data.antistrat.length > 0 && (
        <section className="antistrat">
          <h2>How to play against it</h2>
          <p className="lede">Advice from the anti-strat rules in <code>rules/antistrat.yaml</code>, each tied to the number that triggered it.
            Rules marked as draft are still waiting for a player's review.</p>
          <ul>
            {data.antistrat.map((a, i) => (
              <li key={i}>
                <p className="advice">{a.advice}</p>
                <p className="because">From {a.because.k} of {a.because.n} rounds{!a.reviewed && <span className="draft">Draft rule</span>}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
