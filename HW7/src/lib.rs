use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct Todo {
    pub id: u64,
    pub title: String,
    pub done: bool,
}

#[derive(Debug, Default)]
pub struct TodoStore {
    next_id: u64,
    items: HashMap<u64, Todo>,
}

impl TodoStore {
    pub fn new() -> Self {
        Self {
            next_id: 1,
            items: HashMap::new(),
        }
    }

    pub fn list(&self) -> Vec<Todo> {
        let mut list: Vec<Todo> = self.items.values().cloned().collect();
        list.sort_by_key(|t| t.id);
        list
    }

    pub fn create(&mut self, title: String) -> Result<Todo, &'static str> {
        let trimmed = title.trim();
        if trimmed.is_empty() {
            return Err("title must not be empty");
        }
        let todo = Todo {
            id: self.next_id,
            title: trimmed.to_string(),
            done: false,
        };
        self.next_id += 1;
        self.items.insert(todo.id, todo.clone());
        Ok(todo)
    }

    pub fn delete(&mut self, id: u64) -> bool {
        self.items.remove(&id).is_some()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_create_list_and_delete() {
        let mut store = TodoStore::new();
        let t1 = store.create("寫單元測試".to_string()).unwrap();
        let t2 = store.create("跑 Playwright".to_string()).unwrap();

        assert_eq!(t1.id, 1);
        assert_eq!(store.list().len(), 2);
        assert!(store.delete(t1.id));
        assert!(!store.delete(999));
        assert_eq!(store.list(), vec![t2]);
    }

    #[test]
    fn test_reject_empty_title() {
        let mut store = TodoStore::new();
        let err = store.create("   ".to_string()).unwrap_err();
        assert_eq!(err, "title must not be empty");
    }
}