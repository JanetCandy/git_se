use axum::{extract::Query, routing::get, Json, Router};
use serde::{Deserialize, Serialize};
use std::net::SocketAddr;

#[derive(Deserialize)]
struct ComputeQuery {
    n: Option<u64>,
}

#[derive(Serialize)]
struct ComputeResponse {
    service: &'static str,
    n: u64,
    sum: u128,
}

#[derive(Serialize)]
struct HealthResponse {
    service: &'static str,
    status: &'static str,
}

async fn health() -> Json<HealthResponse> {
    Json(HealthResponse {
        service: "compute-rust",
        status: "ok",
    })
}

async fn compute(Query(q): Query<ComputeQuery>) -> Json<ComputeResponse> {
    let n = q.n.unwrap_or(1000).clamp(1, 100_000) as u128;
    let sum = n * (n + 1) / 2;
    Json(ComputeResponse {
        service: "compute-rust",
        n: n as u64,
        sum,
    })
}

#[tokio::main]
async fn main() {
    let port: u16 = std::env::var("PORT")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(8081);

    let app = Router::new()
        .route("/health", get(health))
        .route("/compute", get(compute));

    let addr = SocketAddr::from(([0, 0, 0, 0], port));
    let listener = tokio::net::TcpListener::bind(addr).await.unwrap();
    axum::serve(listener, app).await.unwrap();
}