# --- local setup (lc copy leaves this out) ---
begin
  require_relative "../../lcutil"  # ListNode, TreeNode
rescue LoadError
end
# --- solution ---

# Definition for singly-linked list.
# class ListNode
#     attr_accessor :val, :next
#     def initialize(val = 0, _next = nil)
#         @val = val
#         @next = _next
#     end
# end
# @param {ListNode} head
# @return {ListNode}
def middle_node(head)
  slow = fast = head

  while fast && fast.next
    slow = slow.next
    fast = fast.next.next
  end
  slow
end
