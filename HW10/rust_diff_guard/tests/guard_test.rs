use janetcandy_diff_guard::score_diff;

#[test]
fn detects_sql_risk() {
    let report = score_diff(["+DROP TABLE sessions;"]);
    assert_eq!(report.level, "MEDIUM");
    assert!(report.matched_tokens.contains(&"sql"));
}