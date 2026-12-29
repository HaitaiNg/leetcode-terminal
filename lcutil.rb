# Local stand-ins for what LeetCode's Ruby environment provides.
# Solutions require this inside begin/rescue, so the same file still works
# when pasted into LeetCode.

class ListNode
  attr_accessor :val, :next

  def initialize(val = 0, _next = nil)
    @val = val
    @next = _next
  end

  def self.from_list(values)
    head = nil
    (values || []).reverse_each { |v| head = ListNode.new(v, head) }
    head
  end

  def to_list
    out = []
    node = self
    while node
      out << node.val
      node = node.next
    end
    out
  end

  def inspect
    "ListNode(#{to_list})"
  end
end

class TreeNode
  attr_accessor :val, :left, :right

  def initialize(val = 0, left = nil, right = nil)
    @val = val
    @left = left
    @right = right
  end

  # Build a tree from LeetCode's level-order format, e.g. [1,nil,2,3].
  def self.from_list(values)
    return nil if values.nil? || values.empty? || values[0].nil?
    root = TreeNode.new(values[0])
    queue = [root]
    i = 1
    while !queue.empty? && i < values.length
      node = queue.shift
      if i < values.length && !values[i].nil?
        node.left = TreeNode.new(values[i])
        queue << node.left
      end
      i += 1
      if i < values.length && !values[i].nil?
        node.right = TreeNode.new(values[i])
        queue << node.right
      end
      i += 1
    end
    root
  end

  def to_list
    out = []
    queue = [self]
    until queue.empty?
      node = queue.shift
      if node.nil?
        out << nil
        next
      end
      out << node.val
      queue << node.left
      queue << node.right
    end
    out.pop while !out.empty? && out[-1].nil?
    out
  end

  def inspect
    "TreeNode(#{to_list})"
  end
end
