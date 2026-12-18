use axum::{
    extract::{Path, State},
    http::StatusCode,
    response::{Html, IntoResponse},
    routing::{delete, get, post},
    Json, Router,
};
use serde::{Deserialize, Serialize};
use std::{
    net::SocketAddr,
    sync::{Arc, Mutex},
};
use todo_web_app::TodoStore;
use tower_http::cors::CorsLayer;

type SharedStore = Arc<Mutex<TodoStore>>;

#[derive(Deserialize)]
struct CreateTodoRequest {
    title: String,
}

#[derive(Serialize)]
struct HealthResponse {
    status: &'static str,
}

async fn index() -> Html<&'static str> {
    Html(include_str!("../web/index.html"))
}

async fn health() -> Json<HealthResponse> {
    Json(HealthResponse { status: "ok" })
}

async fn list_todos(State(store): State<SharedStore>) -> Json<Vec<todo_web_app::Todo>> {
    let guard = store.lock().unwrap();
    Json(guard.list())
}

async fn create_todo(
    State(store): State<SharedStore>,
    Json(payload): Json<CreateTodoRequest>,
) -> impl IntoResponse {
    let mut guard = store.lock().unwrap();
    match guard.create(payload.title) {
        Ok(todo) => (StatusCode::CREATED, Json(serde_json::json!(todo))).into_response(),
        Err(msg) => (
            StatusCode::BAD_REQUEST,
            Json(serde_json::json!({ "error": msg })),
        )
            .into_response(),
    }
}

async fn delete_todo(
    State(store): State<SharedStore>,
    Path(id): Path<u64>,
) -> StatusCode {
    let mut guard = store.lock().unwrap();
    if guard.delete(id) {
        StatusCode::NO_CONTENT
    } else {
        StatusCode::NOT_FOUND
    }
}

#[tokio::main]
async fn main() {
    let store: SharedStore = Arc::new(Mutex::new(TodoStore::new()));

    let app = Router::new()
        .route("/", get(index))
        .route("/api/health", get(health))
        .route("/api/todos", get(list_todos).post(create_todo))
        .route("/api/todos/:id", delete(delete_todo))
        .layer(CorsLayer::permissive())
        .with_state(store);

    let port: u16 = std::env::var("PORT")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(3000);
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    println!("Server running at http://{}", addr);

    let listener = tokio::net::TcpListener::bind(addr).await.unwrap();
    axum::serve(listener, app).await.unwrap();
}