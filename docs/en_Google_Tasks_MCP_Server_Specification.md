# **Technical Specification and System Design for a Local Google Tasks MCP Server**

The rapid development of huge language models has created an urgent need for standardised interfaces that allow these models to interact with external data sources and tools in a secure and efficient manner. The Model Context Protocol (MCP) has emerged as the leading standard for solving this problem by providing a unified protocol for context exchange.1 This report sets out a complete technical specification and application description for a local MCP server dedicated to the Google Tasks API. The system is designed to give AI agents full access to the user's tasks and task lists, enabling advanced planning, organising, and execution of workflows directly via the language model.3

## **Architectural Overview of the Model Context Protocol**

The Model Context Protocol represents a paradigm shift in how AI applications are built. Instead of each integration being written uniquely for each specific language model or platform, MCP creates an abstraction layer that makes tools and data portable between different host systems such as Claude Desktop, IDE extensions, and custom AI agents.1 The architecture for a local Google Tasks MCP server is built on a client-server model where the server is executed in the user's local environment, ensuring that sensitive data and authentication keys remain under the user's direct control.6

The choice of transport mechanism is crucial for the system's performance and security. For local installations, STDIO (Standard Input/Output) is primarily used as the transport protocol.6 In this scenario, the MCP client starts the server as a subprocess and communicates via JSON-RPC messages sent over standard streams.5 This eliminates the need to expose network ports locally and simplifies firewall configurations, whilst providing the lowest possible latency for tool calls.6 For more distributed environments, MCP also supports HTTP with Server-Sent Events (SSE), but for a dedicated Google Tasks integration on a local machine, STDIO is the recommended standard due to its simplicity and robustness.5

By using the FastMCP framework in Python, developers can rapidly define the three pillars of MCP: tools, resources, and prompts.2 The tools represent the executable functions in the Google Tasks API, such as creating or moving a task.3 The resources provide static or dynamic data that the model can load as context, for example, a complete list of current projects.9 Prompts function as predefined templates that guide the model on how best to interact with the tasks, for instance by offering a "morning planning prompt" that automatically compiles the day's key priorities.7

## **Detailed Review of Google Tasks API Resources**

For an MCP server to be considered complete, it must implement support for all parts of the Google Tasks API.3 The API is structured around two main resource types: TaskLists and Tasks.3 Understanding the internal structure and limitations of these resources is crucial for building a stable integration.

### **The TaskList Resource**

A task list functions as a container for individual tasks. Each user has a main list by default, but can create up to 2,000 additional lists to organise different aspects of their life or work.11 A TaskList is a relatively simple resource but carries important metadata for synchronisation and identification.10

| Field | Type | Description and Technical Relevance |
| :---- | :---- | :---- |
| kind | string | Fixed as "tasks\#taskList". Used for type identification in JSON responses.10 |
| id | string | Unique identifier for the list. This ID is required for all operations on the tasks included in the list.10 |
| etag | string | HTTP ETag used for optimistic locking, preventing updates from overwriting each other.10 |
| title | string | The name of the list. Can be up to 1,024 characters long and is the primary field the user interacts with.10 |
| updated | string | Last modification time formatted according to RFC 3339. Critical for determining if local data is current.10 |
| selfLink | string | The full URL to the resource, useful for direct API calls outside the MCP context.10 |

### **The Task Resource**

The task is the central unit in the system. Google Tasks supports a hierarchical structure where tasks can have subtasks, creating a tree structure of work.4 This hierarchy is expressed through the parent and position fields.4

| Field | Type | Detailed Specification |
| :---- | :---- | :---- |
| id | string | Unique identifier for the task.4 |
| title | string | The task's title. Max 1,024 characters.4 |
| notes | string | In-depth description or notes. Max 8,192 characters.4 |
| status | string | Either "needsAction" or "completed". Status controls visibility in many clients.4 |
| due | string | Due date in RFC 3339 format. Note that Google Tasks only stores the date, not the time, for due dates.4 |
| completed | string | Time when the task was marked as detailed. Read-only field.4 |
| parent | string | ID of the parent task. If empty, the task is top-level.4 |
| position | string | A string defining the absolute order amongst sibling tasks.4 |
| links | object | A collection of links to related resources, such as Gmail messages or Drive documents.4 |
| assignmentInfo | object | Contains information if the task was assigned from Google Docs or Chat Spaces.4 |

It is important to note that certain fields are "Output only", meaning they are generated by the server and cannot be set when creating a task.4 An example of this is updated and position. To change a task's position in the list or its hierarchical affiliation, the specific move method must be used instead of a standard update or patch.14

## **Full Implementation of API Methods**

To fulfil the requirement of being able to use the "entire Google Task API", the MCP server must expose tools that map to all available endpoints.3 Each tool needs to be defined with clear parameters and type descriptions so that the language model understands how to generate the calls.8

### **Managing TaskLists**

Operations for task lists allow for high-level organisation. The LLM can use these to create dedicated lists for specific projects it manages for the user.11

1. **list**: Returns all the user's task lists. This is typically the first call an agent makes to understand the overall structure.3 The method supports pagination via maxResults and pageToken.12
2. **get**: Retrieves detailed information about a specific list. Useful if the agent needs to check an ETag or last update time for a specific resource.10
3. **insert**: Creates a new task list. The agent can use this to proactively suggest new categories for the user's work.3
4. **update**: Replaces an entire task list. Requires all fields to be sent.3
5. **patch**: Performs a partial update. This is usually the preferred method for AI agents as it allows changing, for example, only the title without risking overwriting other metadata.3
6. **delete**: Removes a task list. This is a destructive action that also deletes all tasks in the list, and the server should implement safety mechanisms or clear warnings for this.3

### **Managing Tasks**

Tools for individual tasks form the core of the interaction. Support for advanced filtering and hierarchical manipulation is required here.15

1. **list**: Retrieves tasks from a specific list. This tool is extremely powerful thanks to its many filter parameters.17 By setting showCompleted to false, the agent can focus on what actually needs to be done, whilst dueMin and dueMax allow for time-based planning.17
2. **insert**: Creates a new task. Here the agent can set title, notes, due date, and also place the task directly in a hierarchy by specifying parent and previous.15 An important technical limitation is that tasks assigned from Google Docs cannot be created via this API; they can only be read and modified.15
3. **get**: Returns a single task. This includes all metadata like linked resources and assignment info.4
4. **update/patch**: Modifies an existing task. Just as with lists, patch is often safer for AI-generated calls.3
5. **delete**: Deletes a task. If the task is part of an assignment (e.g., from Chat Spaces), the source is also deleted in that system.4
6. **clear**: This is a special method that marks all completed tasks in a list as hidden. They are not permanently deleted but disappear from the standard view in most clients.3
7. **move**: Moves a task within a list or to another list.14 This is technically complex as it involves changing the task's relationship to its parents and siblings. The method supports the parameters parent (to change level in the hierarchy), previous (to change order amongst siblings), and destinationTasklist (to move between lists).14

## **Advanced Hierarchical Logic and Order Management**

A central challenge in the Google Tasks API is how the order of tasks is managed. Unlike many other systems that use simple integers for priority, Google uses a "position" string that enables efficient sorting of thousands of elements without needing to update everyone upon a move.4 For an MCP server, this means the move tool must be implemented with precision.14

When a language model wants to "prioritise a task", it is not enough to change a field. The local server must use the tasks.move call. If the agent wants to move task A to become the first task under task B, parent=B and previous=None are sent.14 If it should lie after task C under the same parent, parent=B and previous=C are sent.14 There are strict rules for these operations: for example, assigned tasks (from Docs/Chat) or recurring tasks cannot have subtasks, and they cannot themselves be made subtasks.14 The server must be able to validate these rules and return informative error messages if the model attempts an invalid action.20

The hierarchy supports up to 2,000 subtasks per task.15 For an AI agent, this implies enormous potential for breaking down complex goals into manageable steps. An agent can be instructed to, when creating a new project (a TaskList), automatically generate a structure of milestones (Tasks) and detailed sub-activities (Subtasks), utilising the API's full capacity for structured data.4

## **Authentication: OAuth 2.0 and PKCE for Local Servers**

Since the MCP server for Google Tasks handles private user data, the security architecture surrounding authentication and authorisation is of highest priority.22 Google requires the use of OAuth 2.0, and for a local desktop application like an MCP server, the "Installed App Flow" standard with Proof Key for Code Exchange (PKCE) is the prescribed method.24

### **Implementation Steps for Authentication**

First, the developer must register a client in the Google Cloud Console.22 It is important to choose the right client type, in this case "Desktop app" or "iOS/Android" depending on the platform, but for a Python-based local server, the Desktop profile applies.22 In the console, the Google Tasks API is activated and the necessary permissions (scopes) defined, primarily https://www.googleapis.com/auth/tasks.26

The flow itself works as follows:

1. **Code Verification**: The server generates a code\_verifier (a cryptographically random string) and a code\_challenge which is a hash of the verifier.24
2. **Authorisation Request**: The server sends the user to Google's login page with the challenge as a parameter. The user grants consent to the application.22
3. **Response Handling**: After approval, the user is redirected back (often to a local port the server listens on, e.g., http://localhost:8080) with an authorisation code.24
4. **Token Exchange**: The server sends the code along with the original code\_verifier to Google's token endpoint. Google verifies that the call comes from the same application that initiated the flow and issues an access\_token and a refresh\_token.23

### **Secure Storage and Token Rotation**

An access\_token is short-lived, typically valid for one hour.28 For the server to function seamlessly in the background without the user needing to log in at every start, the refresh\_token must be stored securely.28 In a local environment, the server should avoid storing tokens in plaintext files.28 Instead, the use of platform-specific secure storage like Windows Credential Manager or macOS Keychain is recommended.28

Token rotation is another critical security feature.29 Each time a refresh\_token is used to fetch a new access\_token, Google also issues a new refresh\_token and invalidates the old one.29 This creates a secure chain of tokens and drastically reduces the risk if a token were to leak.29 The MCP server must implement logic to handle this exchange and update its local secure storage upon each successful rotation.29

## **System Design with FastMCP and Python**

FastMCP is a framework built on top of the official MCP Python SDK, designed to minimise boilerplate and maximise developer productivity.2 By using Python decorators, we can map Google Tasks API functions to MCP tools in a way that feels natural for the language.2

### **Structural Composition of the Server**

The server is initiated by creating an instance of FastMCP.6 Each API method from Google Tasks is then mapped to an asynchronous Python function. The use of asynchronous functions (async def) is important because MCP clients often make multiple simultaneous calls, for example, to retrieve resources at the same time a tool is executed.6 FastMCP handles this through an internal event loop ensuring the server remains responsive.6

| Component | Function in Google Tasks MCP Server |
| :---- | :---- |
| **Pydantic Models** | Used to define strict schemas for Tasks and TaskLists. This ensures the LLM sends correctly formatted data before an API call is even initiated.8 |
| **Context Logging** | By using ctx.log(), the server can send debug information back to the client (e.g., Claude Desktop) without disrupting the STDIO protocol.31 |
| **Error Transforms** | Transforms Google API error codes (like 403 or 429\) into human-readable instructions for the language model, so it can understand why an action failed.20 |
| **Rate Limiting** | Implements local "throttling" to respect Google's quotas and avoid the application being blocked.20 |

### **Tool Implementation via Decorators**

When a function is decorated with @mcp.tool(), FastMCP automatically inspects the function's signature and type annotations to generate a JSON schema.8 This schema is sent to the language model so it knows exactly which parameters are required.8 For example, for create\_task, we can define parameters like title: str, notes: Optional\[str\], and due\_date: Optional\[datetime\].8 FastMCP handles the conversion between Python types and MCP protocol JSON types seamlessly.8

## **Error Handling, Quotas, and API Limitations**

A robust system must be able to handle the inevitable errors that arise when interacting with a cloud-based API.20 Google Tasks API has specific quotas and limits that an MCP server must navigate to provide a good user experience.21

### **Handling Quota and Rate Limits**

Google applies several types of limits: daily quotas for the project, per-user limits, and speed limits for simultaneous calls.20 If an AI agent starts sending hundreds of calls in rapid succession (which can happen if it gets stuck in a loop), the API will return a 403 User Rate Limit Exceeded or 429 Too Many Requests.20

The technical specification for the server therefore includes an "Exponential Backoff" algorithm.20 Upon a rate-related error, the server should not immediately give up and report an error to the user. Instead, it should wait a short time, which increases exponentially with repeated errors, before trying again.20 This is standard practice for Google Cloud services and ensures maximum availability even during periods of high load.20

### **Interpreting Error Codes for LLM Context**

A unique aspect of MCP servers is that the recipient of an error message is often a language model, not a human. Therefore, the server should transform technical errors into semantic instructions.1

| HTTP Code | Technical Error | Semantic Transformation for AI |
| :---- | :---- | :---- |
| 400 | Bad Request | "The parameter 'due' is incorrectly formatted. Use RFC 3339 format, e.g., '2025-04-10T12:00:00Z'." 21 |
| 401 | Unauthorized | "Session has expired. I need to initiate a new authentication." 20 |
| 403 | Forbidden | "This action is not allowed. It may be because the task is read-only or a quota has been reached." 20 |
| 404 | Not Found | "The task or list you are trying to reach no longer exists. Check the ID." 20 |

By giving the model this sort of specific feedback, it can often correct its own behaviour (e.g., by reformatting a date) without the user needing to intervene.1

## **Resource Management and Dynamic Context**

Besides active tools, an MCP server can expose "Resources" allowing the AI to load large amounts of data in a structured way.1 For Google Tasks, this could involve exposing entire task lists as dynamic resources via URI patterns like tasks://{list\_id}/full\_view.7

When an agent requests a resource, the server executes necessary API calls and compiles the result into a format optimised for the model's context window.1 Instead of just returning raw JSON, the server can format the information as a readable Markdown table or a hierarchical bulleted list, which often yields better reasoning results.1 FastMCP also supports "Resource Templates", enabling the definition of patterns for resources generated on-the-fly based on the user's current needs.9

## **Deployment and Local Integration**

Finally, the MCP server must be easy to install and run in the user's environment. The recommended method is to package the server as a Python application manageable via uv or pip.2

### **Configuration for Claude Desktop**

Claude Desktop is currently the primary host for MCP servers. To integrate the Google Tasks server, a configuration is added to the file claude\_desktop\_config.json.5 This file instructs Claude on how the server should be started and which environment variables to pass, such as GOOGLE\_CLIENT\_ID and GOOGLE\_CLIENT\_SECRET.5

Example configuration block:

JSON

"mcpServers": {
  "google-tasks-local": {
    "command": "uv",
    "args": \[
      "run",
      "--with", "fastmcp",
      "--with", "google-api-python-client",
      "path/to/your/server.py"
    \],
    "env": {
      "GOOGLE\_CLIENT\_ID": "your\_id",
      "GOOGLE\_CLIENT\_SECRET": "your\_secret",
      "TOKEN\_STORAGE\_PATH": "\~/.config/mcp-google-tasks/tokens.json"
    }
  }
}

This setup allows Claude to automatically start the server in the background upon startup.6 Since transport occurs via STDIO, there are no external dependencies or network configurations for the user to handle after the initial OAuth login.6

## **Conclusion and Future Outlook**

Implementing a complete MCP server for Google Tasks according to this specification gives users an unprecedented level of control and automation over their personal productivity.1 By combining the power of the Google Tasks API with the standardised flexibility of the Model Context Protocol, a bridge is created between static data and intelligent action.2

The system is not just a technical solution for managing lists; it is a cornerstone in the emerging ecosystem of AI agents.1 Future expansions of this server could include integrations with Google Calendar to create a unified view of time and tasks, or the use of advanced prompt engineering to let the agent act as a proactive project manager.13 By strictly adhering to the specifications for OAuth 2.0, PKCE, and Google Tasks' hierarchical models, it ensures that the solution is secure, scalable, and ready for a future where AI is an integral part of our daily digital lives.14