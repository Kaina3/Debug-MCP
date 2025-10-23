# Data Model: Python Debugging MCP Tool

## Entities

### DebugSession
- id: string (UUID)
- status: enum [idle, running, paused, completed, error]
- entry: string (project-relative path)
- args: string[]
- env: map<string,string>
- createdAt: datetime
- updatedAt: datetime
- lastBreakpoint: BreakpointTarget | null
- timings: {
  - lastRunMs: number | null
  - totalCpuTimeMs: number
}

### BreakpointTarget
- file: string (project-relative path)
- line: integer (1-based)
- hitCount: integer

### VariableSnapshot
- capturedAt: datetime
- frameFile: string
- frameLine: integer
- locals: array<VariableValue>

### VariableValue
- name: string
- type: string
- repr: string (truncated)
- sizeBytes: integer | null
- isTruncated: boolean
- children: array<VariableValue> (bounded depth)

### ExecutionOutcome
- reached: boolean
- completed: boolean
- error: null | {
  - type: string
  - message: string
  - traceback: string (truncated)
}
- durationMs: number

## Relationships
- DebugSession has many BreakpointTarget (active set)
- VariableSnapshot is produced when a BreakpointTarget is hit within a DebugSession

## Validation Rules
- file must resolve within workspace and exist
- line must be within file line count
- args length ≤ 20; each arg length ≤ 512 chars
- env keys ≤ 64 chars; values ≤ 1024 chars; max 50 entries
- variable snapshot truncation: max depth=2, max items per container=50, max repr length=256
