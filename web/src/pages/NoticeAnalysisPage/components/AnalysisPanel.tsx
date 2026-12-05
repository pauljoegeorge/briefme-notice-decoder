import type { AnalysisResult } from "../types/analysis";

type Props = {
	analysis: AnalysisResult;
	activeLine: number | null;
	onSelectLine: (index: number) => void;
};

const CARDS = [
	["01", "What happened", "what_happened"],
	["02", "Do I need to act?", "action_needed"],
	["03", "Key details", "key_details"],
] as const;

export function AnalysisPanel({ analysis, activeLine, onSelectLine }: Props) {
	return (
		<section className="answer-panel" aria-label="Preliminary reading">
			<div className="section-head">
				<h2>Preliminary reading</h2>
				<span className={`risk ${analysis.risk}`}>{analysis.risk}</span>
			</div>
			<p className="warning">{analysis.warning}</p>
			{CARDS.map(([number, title, key]) => (
				<div className="answer-card" key={key}>
					<div className="card-number">{number}</div>
					<div>
						<h3>{title}</h3>
						<p>{analysis[key]}</p>
					</div>
				</div>
			))}
			<div className="fields">
				<h3>Details linked to the photo</h3>
				{analysis.fields.length === 0 && <p>No details extracted.</p>}
				{analysis.fields.map((field) => (
					<div
						className={`field ${activeLine !== null && (activeLine === field.source_line || activeLine === field.label_line) ? "active" : ""}`}
						key={`${field.label}-${field.value}-${field.source_line}-${field.source_quote}`}
					>
						{field.label_line != null ? (
							<button
								type="button"
								className="field-label"
								aria-label={`Show source label for ${field.value}`}
								title="Show label on photo"
								onClick={() =>
									onSelectLine(field.label_line ?? field.source_line)
								}
							>
								{field.label}
							</button>
						) : (
							<span className="field-label">{field.label}</span>
						)}
						<button
							type="button"
							className="field-value"
							aria-label={`${field.needs_verification ? "Verify" : "Show source for"} ${field.label} ${field.value}`}
							onClick={() => onSelectLine(field.source_line)}
						>
							<strong>{field.value}</strong>
							<small>
								{field.needs_verification ? "Verify on photo" : "Show source ↗"}
							</small>
						</button>
					</div>
				))}
			</div>
		</section>
	);
}
