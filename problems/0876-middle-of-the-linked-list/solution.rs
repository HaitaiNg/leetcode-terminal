// --- local setup (lc copy leaves this out) ---
#[allow(unused_imports)]
use crate::util::*;
#[cfg(test)]
#[path = "tests.rs"]
mod tests;
pub struct Solution;
// --- solution ---

// Definition for singly-linked list.
// #[derive(PartialEq, Eq, Clone, Debug)]
// pub struct ListNode {
//   pub val: i32,
//   pub next: Option<Box<ListNode>>
// }
//
// impl ListNode {
//   #[inline]
//   fn new(val: i32) -> Self {
//     ListNode {
//       next: None,
//       val
//     }
//   }
// }
impl Solution {
    pub fn middle_node(head: Option<Box<ListNode>>) -> Option<Box<ListNode>> {
        // Box gives each node a single owner, so walk with borrowed references
        // and clone the list from the middle node onward at the end.
        let mut slow = &head;
        let mut fast = &head;

        while let Some(f) = fast {
            match &f.next {
                Some(next) => {
                    fast = &next.next;
                    slow = &slow.as_ref().unwrap().next;
                }
                None => break,
            }
        }
        slow.clone()
    }
}
