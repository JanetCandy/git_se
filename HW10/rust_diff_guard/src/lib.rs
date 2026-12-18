#[derive(Debug, PartialEq, Eq)]
pub struct RiskReport {
    pub score: u8,
    pub level: &'static str,
    pub matched_tokens: Vec<&'static str>,
}

const HIGH_RISK_TOKENS: [&str; 7] = [
    "auth", "token", "secret", "migration", "schema", "rbac", "sql",
];

pub fn score_diff<'a>(lines: impl IntoIterator<Item = &'a str>) -> RiskReport {
    let mut added_count: usize = 0;
    let mut joined = String::new();

    for line in lines {
        if line.starts_with('+') && !line.starts_with("+++") {
            added_count += 1;
            joined.push_str(&line[1..].to_lowercase());
            joined.push('\n');
        }
    }

    let matched_tokens: Vec<&'static str> = HIGH_RISK_TOKENS
        .iter()
        .copied()
        .filter(|tok| joined.contains(tok))
        .collect();

    let raw = added_count.saturating_mul(2) + matched_tokens.len().saturating_mul(25);
    let score = raw.min(100) as u8;
    let level = if score >= 60 {
        "HIGH"
    } else if score >= 25 {
        "MEDIUM"
    } else {
        "LOW"
    };

    RiskReport {
        score,
        level,
        matched_tokens,
    }
}