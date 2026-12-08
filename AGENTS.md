## General Guidelines

- Apply a high standard to engineering excellence: lint, test failures, and test flakiness. If you see one, even if it is not caused by what you are working on right now, still get it fixed.
- Always try to structure files as most important in the beginning of the file and least important concern at the end of the file. Better yet break out helper logic generic enough outside. 
- Make everything modular, reusable and use directory hierarchy to scope different code for different concerns. 
- Always comment in detail and in simple terms as to what the intention of the code you implemented is when your write code.
- If there's a better approach to what I instructed check in with me with your better solution before executing what I instructed. We might the approach.
- Run linting at the end of your changes to the files you touched when available.
- Try not to reinvent the wheel for everything. If for an action there's a well established library. Confirm with me and add it.
- Prefer local clarity over premature abstraction
- Avoid introducing helper functions, wrappers, factories, builders, adapters, or utilities for logic used only once or twice when the extracted code is short, readable, and specific to its call site.
- Do not extract code merely to reduce line count or make a call site look cleaner. Extraction is justified only when it creates a meaningful named concept, removes genuinely complex logic, establishes a reusable boundary, or is likely to be reused across independent areas of the codebase.
- Prefer keeping simple logic inline when reading the helper would require jumping to another location without adding understanding.
Before adding a new helper, ask:
  1. Does its name communicate a real domain concept or behavior?
  2. Does it encapsulate non-trivial logic, validation, or branching?
  3. Is it reused enough to outweigh the indirection?
  4. Would keeping it inline be easier for a reader to understand?
  If the answer is no to these, keep the code inline. When uncertain, favor duplication of a few clear lines over a one-off abstraction.
