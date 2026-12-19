"""Question bank for role-based skill assessments.

Each subject has 4 topics with 3 questions each (12 questions). The topic tag is what the result page uses to work out
strong and weak areas. Question ids are "<subject>-<n>" and must never be renumbered: saved attempts point at them.
A question is (topic, text, [4 options], index of the correct option, short explanation).
"""

SUBJECTS = {
    "html-css": {
        "name": "HTML & CSS",
        "learn": "https://developer.mozilla.org/en-US/docs/Learn/HTML",
        "topics": {"semantics": "HTML semantics", "forms": "Forms & accessibility", "layout": "CSS layout (Flexbox & Grid)", "selectors": "Selectors & specificity"},
        "questions": [
            ("semantics", "Which element is best for the main navigation links of a page?", ["<div class=\"nav\">", "<nav>", "<menu>", "<section>"], 1, "<nav> tells browsers and screen readers that the block holds the main navigation."),
            ("semantics", "Which tag should hold the single most important heading of a page?", ["<header>", "<title>", "<h1>", "<strong>"], 2, "<h1> is the top-level heading; <title> only sets the browser tab text."),
            ("semantics", "What is the correct use of the <article> element?", ["Any box that needs styling", "Self-contained content that makes sense on its own, like a blog post", "Only for news websites", "The page footer"], 1, "<article> marks independent, reusable content such as a post, comment or card."),
            ("forms", "Why should every input have a <label> linked with for/id?", ["It makes the input bigger", "Screen readers announce it and clicking the label focuses the input", "It is needed for the form to submit", "It validates the value"], 1, "A linked label gives the input an accessible name and a larger click target."),
            ("forms", "Which attribute makes a form field mandatory in plain HTML?", ["mandatory", "validate", "required", "needed"], 2, "The boolean 'required' attribute blocks submission while the field is empty."),
            ("forms", "What does the alt attribute on <img> provide?", ["A tooltip only", "Text shown when the image fails and read by screen readers", "The image file name", "Lazy loading"], 1, "alt is the text alternative used by assistive technology and when the image cannot load."),
            ("layout", "In Flexbox, which property aligns items along the main axis?", ["align-items", "justify-content", "align-content", "flex-wrap"], 1, "justify-content works on the main axis; align-items works on the cross axis."),
            ("layout", "What does 'display: grid; grid-template-columns: repeat(3, 1fr);' create?", ["3 rows of equal height", "3 equal-width columns", "A 3px gap", "3 nested grids"], 1, "repeat(3, 1fr) makes three columns that share the free space equally."),
            ("layout", "Which 'position' value keeps an element fixed while it scrolls inside its container until a threshold?", ["absolute", "fixed", "sticky", "relative"], 2, "position: sticky acts relative until the scroll threshold, then sticks."),
            ("selectors", "Which selector has the highest specificity?", [".card p", "#main", "div p span", "p:hover"], 1, "An id selector (1,0,0) beats any number of class or element selectors."),
            ("selectors", "What does the selector 'ul > li' match?", ["Every li on the page", "li elements that are direct children of a ul", "The ul before an li", "li elements after a ul"], 1, "'>' is the child combinator: only direct children match."),
            ("selectors", "What does the box-sizing: border-box rule change?", ["Adds a border", "Width and height include padding and border", "Removes margins", "Makes the box a flex container"], 1, "With border-box, padding and border are counted inside the set width and height."),
        ],
    },
    "javascript": {
        "name": "JavaScript",
        "learn": "https://javascript.info/",
        "topics": {"types": "Data types & coercion", "functions": "Functions, scope & closures", "async": "Async (Promises & async/await)", "arrays": "Arrays & objects"},
        "questions": [
            ("types", "What is the result of typeof null?", ["'null'", "'undefined'", "'object'", "'number'"], 2, "A long-standing JavaScript quirk: typeof null returns 'object'."),
            ("types", "What does '5' + 3 evaluate to?", ["8", "'53'", "NaN", "Error"], 1, "With + and a string, the number is converted to a string and concatenated."),
            ("types", "Which comparison avoids type coercion?", ["==", "===", "=", "=>"], 1, "=== checks value and type without converting either side."),
            ("functions", "What is a closure?", ["A function that has finished running", "A function that remembers variables from the scope where it was created", "A way to close a browser tab", "A private class"], 1, "Closures keep access to outer variables even after the outer function returns."),
            ("functions", "What is the main difference of let compared with var?", ["let is function-scoped", "let is block-scoped and is not hoisted as usable", "let cannot be reassigned", "There is no difference"], 1, "let is block-scoped and sits in the temporal dead zone until declared."),
            ("functions", "Inside an arrow function, what does 'this' refer to?", ["The arrow function itself", "The 'this' of the surrounding scope", "Always window", "Always undefined"], 1, "Arrow functions do not bind their own 'this'; they use the enclosing one."),
            ("async", "What does an async function always return?", ["undefined", "A Promise", "A callback", "The raw value"], 1, "async functions wrap their return value in a Promise."),
            ("async", "What does Promise.all([...]) do if one promise rejects?", ["Ignores it", "Rejects immediately with that error", "Waits forever", "Returns partial results"], 1, "Promise.all fails fast; use Promise.allSettled to get every result."),
            ("async", "In what order do these log? console.log(1); setTimeout(()=>console.log(2),0); Promise.resolve().then(()=>console.log(3)); console.log(4)", ["1 2 3 4", "1 4 3 2", "1 4 2 3", "1 3 4 2"], 1, "Sync code runs first, then microtasks (promises), then macrotasks (setTimeout)."),
            ("arrays", "Which array method returns a new array without changing the original?", ["push", "splice", "map", "sort"], 2, "map builds a new array; push, splice and sort mutate the original."),
            ("arrays", "What does [1, 2, 3].reduce((a, b) => a + b, 0) return?", ["'123'", "6", "[1,2,3]", "0"], 1, "reduce accumulates: 0+1+2+3 = 6."),
            ("arrays", "How do you make a shallow copy of an object obj?", ["obj.copy()", "{ ...obj }", "copy(obj)", "obj = obj"], 1, "Spread syntax copies own enumerable properties into a new object (one level deep)."),
        ],
    },
    "react": {
        "name": "React",
        "learn": "https://react.dev/learn",
        "topics": {"components": "Components & props", "state": "State & hooks", "rendering": "Rendering & lists", "effects": "Effects & data fetching"},
        "questions": [
            ("components", "How does a parent pass data to a child component?", ["Through state", "Through props", "Through context only", "Through refs"], 1, "Props are the inputs a parent passes down to a child."),
            ("components", "Can a child component change the props it receives?", ["Yes, directly", "No, props are read-only", "Only strings", "Only in class components"], 1, "Props are read-only; the child asks the parent (via a callback) to change them."),
            ("components", "What must a React component name start with?", ["A lowercase letter", "A capital letter", "'use'", "An underscore"], 1, "Capitalised names tell JSX it is a component, not an HTML tag."),
            ("state", "Why should you not change state directly like state.count = 5?", ["It is slower", "React will not re-render because it does not know the state changed", "It throws an error", "It deletes the state"], 1, "Use the setter (setCount) so React schedules a re-render."),
            ("state", "Where is it allowed to call hooks like useState?", ["Inside loops and conditions", "At the top level of a component or custom hook", "In any normal function", "Only in class components"], 1, "Hooks must run in the same order on every render, so only at the top level."),
            ("state", "What is the safest way to increase a counter based on its previous value?", ["setCount(count + 1)", "setCount(c => c + 1)", "count++", "setCount(++count)"], 1, "The updater function always receives the latest state."),
            ("rendering", "Why does React need a 'key' prop when rendering a list?", ["For styling", "To identify which items changed, moved or were removed", "To sort the list", "It is optional decoration"], 1, "Stable keys let React match items between renders correctly."),
            ("rendering", "Which is the worst choice for a key in a list that can be reordered?", ["A database id", "A unique slug", "The array index", "A UUID stored with the item"], 2, "Index keys break when items are reordered or inserted, causing wrong state."),
            ("rendering", "What does a component return to render nothing?", ["false or null", "0", "undefined only", "An empty string only"], 0, "Returning null (or false in JSX) renders nothing."),
            ("effects", "When does useEffect(fn, []) run?", ["On every render", "Once after the first render (mount)", "Before the first render", "Never"], 1, "An empty dependency array runs the effect after mount only."),
            ("effects", "What is the cleanup function returned from useEffect for?", ["Clearing the console", "Undoing the effect, e.g. removing listeners or cancelling timers", "Resetting state", "Deleting the component"], 1, "Cleanup runs before the next effect and on unmount to avoid leaks."),
            ("effects", "A fetch in useEffect sets state after the component has unmounted. How do you prevent this?", ["Use var", "Track an 'ignore/active' flag or AbortController in the cleanup", "Call the fetch twice", "Use setTimeout"], 1, "Cancel or ignore the result in cleanup so stale requests do not update state."),
        ],
    },
    "python": {
        "name": "Python",
        "learn": "https://docs.python.org/3/tutorial/",
        "topics": {"types": "Data types & collections", "functions": "Functions & control flow", "oop": "Object-oriented Python", "errors": "Errors, files & modules"},
        "questions": [
            ("types", "Which of these is immutable?", ["list", "dict", "set", "tuple"], 3, "Tuples cannot be changed after creation; lists, dicts and sets can."),
            ("types", "What does len({'a': 1, 'b': 2}) return?", ["1", "2", "4", "Error"], 1, "len of a dict is the number of keys."),
            ("types", "What is the output of [x * 2 for x in range(3)]?", ["[2, 4, 6]", "[0, 2, 4]", "[0, 1, 2]", "[1, 2, 3]"], 1, "range(3) is 0, 1, 2; doubled gives 0, 2, 4."),
            ("functions", "What is wrong with def add(item, items=[]): ...?", ["Nothing", "The default list is shared between calls", "Lists cannot be defaults syntactically", "items must come first"], 1, "Default values are created once; use items=None and create a new list inside."),
            ("functions", "What do *args and **kwargs collect?", ["Only numbers", "Extra positional arguments as a tuple and extra keyword arguments as a dict", "Global variables", "Return values"], 1, "*args is a tuple of positional extras; **kwargs is a dict of keyword extras."),
            ("functions", "What does a function return if it has no return statement?", ["0", "None", "False", "An empty string"], 1, "Python functions return None by default."),
            ("oop", "What is 'self' in a Python method?", ["A keyword for the class", "The instance the method is called on", "A global variable", "The parent class"], 1, "self is the instance, passed automatically as the first argument."),
            ("oop", "Which method is called when you create an object with MyClass()?", ["__new_object__", "__init__", "__call__", "__start__"], 1, "__init__ initialises the new instance."),
            ("oop", "What does super().__init__() do in a subclass?", ["Deletes the parent", "Calls the parent class's __init__", "Creates a new class", "Nothing"], 1, "super() reaches the parent class so its setup also runs."),
            ("errors", "Which block always runs whether or not an exception happened?", ["except", "else", "finally", "raise"], 2, "finally runs in every case, useful for cleanup."),
            ("errors", "Why use 'with open(path) as f:'?", ["It is faster", "The file is closed automatically even if an error occurs", "It opens files in binary", "It locks the file"], 1, "The context manager guarantees the file is closed."),
            ("errors", "What does 'if __name__ == \"__main__\":' check?", ["The Python version", "Whether the file is run directly rather than imported", "The OS", "Whether main() exists"], 1, "Code under it runs only when the file is executed as a script."),
        ],
    },
    "java": {
        "name": "Java",
        "learn": "https://dev.java/learn/",
        "topics": {"oop": "OOP in Java", "collections": "Collections", "exceptions": "Exceptions", "core": "Core Java & strings"},
        "questions": [
            ("oop", "Which concept lets a subclass provide its own version of a parent method?", ["Overloading", "Overriding", "Encapsulation", "Abstraction"], 1, "Overriding replaces an inherited method with the same signature."),
            ("oop", "Can a Java class extend more than one class?", ["Yes", "No, but it can implement many interfaces", "Only abstract classes", "Only in Java 17+"], 1, "Java has single class inheritance; interfaces give multiple types."),
            ("oop", "What does the 'private' modifier do?", ["Visible in the package", "Visible only inside the same class", "Visible to subclasses", "Visible everywhere"], 1, "private hides the member from every other class (encapsulation)."),
            ("collections", "Which collection does not allow duplicate elements?", ["ArrayList", "LinkedList", "HashSet", "Vector"], 2, "A Set keeps unique elements only."),
            ("collections", "Which is best for fast key-based lookup?", ["ArrayList", "HashMap", "LinkedList", "Stack"], 1, "HashMap gives average O(1) get and put by key."),
            ("collections", "What must you override together with equals() for objects used as HashMap keys?", ["toString()", "hashCode()", "compareTo()", "clone()"], 1, "Equal objects must have equal hash codes or lookups fail."),
            ("exceptions", "Which of these is a checked exception?", ["NullPointerException", "ArithmeticException", "IOException", "ArrayIndexOutOfBoundsException"], 2, "IOException must be caught or declared; the others are runtime exceptions."),
            ("exceptions", "What does try-with-resources do?", ["Retries the code", "Closes AutoCloseable resources automatically", "Ignores exceptions", "Runs code in parallel"], 1, "Resources declared in try(...) are closed at the end."),
            ("exceptions", "What does the 'throws' keyword in a method signature mean?", ["The method always throws", "The method may pass these exceptions to the caller", "It catches exceptions", "It creates an exception"], 1, "throws declares exceptions the caller must handle."),
            ("core", "Why compare strings with equals() instead of ==?", ["== is slower", "== compares references, equals() compares content", "equals() ignores case", "There is no difference"], 1, "Two different String objects can hold the same text."),
            ("core", "Why is String immutable a benefit?", ["Uses more memory", "It is safe to share between threads and in the string pool", "It is faster to modify", "It allows null"], 1, "Immutable strings can be shared and cached safely."),
            ("core", "Which is better for building a string inside a large loop?", ["String +=", "StringBuilder", "String.concat in each step", "char[] only"], 1, "StringBuilder avoids creating a new String on every iteration."),
        ],
    },
    "sql": {
        "name": "SQL & Databases",
        "learn": "https://sqlbolt.com/",
        "topics": {"basics": "Querying basics", "joins": "Joins", "aggregation": "Aggregation & grouping", "design": "Keys, indexes & transactions"},
        "questions": [
            ("basics", "Which clause filters rows before grouping?", ["HAVING", "WHERE", "ORDER BY", "GROUP BY"], 1, "WHERE filters rows; HAVING filters groups after aggregation."),
            ("basics", "How do you find rows where email is missing (NULL)?", ["WHERE email = NULL", "WHERE email IS NULL", "WHERE email == ''", "WHERE NULL(email)"], 1, "NULL is not equal to anything; use IS NULL."),
            ("basics", "Which keyword removes duplicate rows from the result?", ["UNIQUE", "DISTINCT", "DIFFERENT", "SINGLE"], 1, "SELECT DISTINCT returns each different row once."),
            ("joins", "Which join returns all rows from the left table even without a match?", ["INNER JOIN", "LEFT JOIN", "RIGHT JOIN only", "CROSS JOIN"], 1, "LEFT JOIN keeps every left row and fills missing right columns with NULL."),
            ("joins", "What does an INNER JOIN return?", ["All rows from both tables", "Only rows with matching values in both tables", "Only unmatched rows", "The left table only"], 1, "INNER JOIN keeps only the matching pairs."),
            ("joins", "A CROSS JOIN of 10 rows with 5 rows returns how many rows?", ["15", "10", "50", "5"], 2, "A cross join pairs every row with every row: 10 x 5."),
            ("aggregation", "Which query counts employees in each department?", ["SELECT dept, COUNT(*) FROM emp", "SELECT dept, COUNT(*) FROM emp GROUP BY dept", "SELECT COUNT(dept) FROM emp ORDER BY dept", "SELECT dept FROM emp HAVING COUNT(*)"], 1, "GROUP BY dept makes one group per department for COUNT."),
            ("aggregation", "Which clause keeps only departments with more than 5 employees?", ["WHERE COUNT(*) > 5", "HAVING COUNT(*) > 5", "LIMIT 5", "FILTER 5"], 1, "Conditions on aggregates go in HAVING."),
            ("aggregation", "What does COUNT(column) skip?", ["Zeros", "NULL values", "Duplicates", "Nothing"], 1, "COUNT(column) ignores NULLs; COUNT(*) counts every row."),
            ("design", "What does a primary key guarantee?", ["Fast inserts", "Each row is unique and not NULL", "Sorted storage only", "Foreign links"], 1, "A primary key uniquely identifies each row and cannot be NULL."),
            ("design", "What is the main cost of adding an index?", ["Slower reads", "Slower writes and extra storage", "Data loss", "No cost"], 1, "Indexes speed up reads but must be updated on every insert/update."),
            ("design", "What does 'A' (atomicity) in ACID mean?", ["Data is encrypted", "A transaction happens fully or not at all", "Queries run in parallel", "Data is always available"], 1, "Atomicity means all steps commit together or are rolled back."),
        ],
    },
    "dsa": {
        "name": "Data Structures & Algorithms",
        "learn": "https://www.geeksforgeeks.org/learn-data-structures-and-algorithms-dsa-tutorial/",
        "topics": {"complexity": "Time & space complexity", "searching": "Searching & sorting", "linear": "Stacks, queues & linked lists", "trees": "Trees, graphs & hashing"},
        "questions": [
            ("complexity", "What is the time complexity of binary search on a sorted array?", ["O(n)", "O(log n)", "O(n log n)", "O(1)"], 1, "Binary search halves the range every step."),
            ("complexity", "Two nested loops each running n times give which complexity?", ["O(n)", "O(2n)", "O(n^2)", "O(log n)"], 2, "n iterations inside n iterations is n x n."),
            ("complexity", "What is the time to access arr[i] in an array?", ["O(1)", "O(n)", "O(log n)", "O(i)"], 0, "Arrays allow direct index access in constant time."),
            ("searching", "What is the average time complexity of merge sort?", ["O(n)", "O(n log n)", "O(n^2)", "O(log n)"], 1, "Merge sort splits log n times and merges n items per level."),
            ("searching", "Binary search requires the data to be:", ["Unique", "Sorted", "Numbers only", "In a linked list"], 1, "Binary search only works on sorted data."),
            ("searching", "Which sort is stable and in-place for small/nearly sorted inputs and runs O(n) at best?", ["Quick sort", "Insertion sort", "Heap sort", "Selection sort"], 1, "Insertion sort is O(n) on already sorted data and is stable."),
            ("linear", "Which structure follows Last In, First Out?", ["Queue", "Stack", "Linked list", "Heap"], 1, "A stack pops the most recently pushed item first."),
            ("linear", "Which data structure is used for breadth-first search?", ["Stack", "Queue", "Tree", "Set"], 1, "BFS visits nodes level by level using a FIFO queue."),
            ("linear", "Inserting at the head of a singly linked list takes:", ["O(n)", "O(1)", "O(log n)", "O(n^2)"], 1, "Only the head pointer changes, so it is constant time."),
            ("trees", "An in-order traversal of a binary search tree gives values in:", ["Random order", "Sorted order", "Reverse insertion order", "Level order"], 1, "In-order (left, node, right) on a BST visits values in ascending order."),
            ("trees", "What is the average lookup time in a hash table?", ["O(1)", "O(n)", "O(log n)", "O(n log n)"], 0, "Hashing jumps straight to the bucket; collisions make the worst case O(n)."),
            ("trees", "Which algorithm finds the shortest path in a graph with non-negative weights?", ["DFS", "Dijkstra's algorithm", "Bubble sort", "Kruskal's algorithm"], 1, "Dijkstra's algorithm computes shortest paths when weights are non-negative."),
        ],
    },
    "git": {
        "name": "Git & Version Control",
        "learn": "https://git-scm.com/book/en/v2",
        "topics": {"basics": "Git basics", "branching": "Branching & merging", "remote": "Remotes & collaboration", "undo": "Undoing changes"},
        "questions": [
            ("basics", "Which command stages changes for the next commit?", ["git commit", "git add", "git push", "git stage-all"], 1, "git add moves changes into the staging area."),
            ("basics", "What does git status show?", ["Commit history", "Changed, staged and untracked files", "Remote URLs", "Branches on GitHub"], 1, "git status summarises the working tree and staging area."),
            ("basics", "What is the purpose of a .gitignore file?", ["Delete files", "List files Git should not track", "Hide commits", "Speed up Git"], 1, "Patterns in .gitignore keep files such as secrets and builds out of the repo."),
            ("branching", "Which command creates and switches to a new branch 'feature'?", ["git branch feature --go", "git switch -c feature", "git merge feature", "git new feature"], 1, "git switch -c (or git checkout -b) creates and checks out a branch."),
            ("branching", "When does a merge conflict happen?", ["Two branches change the same lines differently", "A branch is deleted", "You push too often", "Files are renamed"], 0, "Git cannot choose between two different edits to the same lines."),
            ("branching", "What does git rebase main do on a feature branch?", ["Deletes main", "Replays the feature commits on top of the latest main", "Merges feature into main", "Creates a tag"], 1, "Rebase moves your commits so they start from the tip of main."),
            ("remote", "What is the difference between git fetch and git pull?", ["None", "fetch downloads only; pull downloads and merges", "pull only uploads", "fetch deletes local changes"], 1, "pull = fetch + merge (or rebase)."),
            ("remote", "What is a pull request?", ["A git command", "A request to review and merge a branch on a hosting platform", "Downloading a repo", "A conflict"], 1, "PRs are a GitHub/GitLab feature for review before merging."),
            ("remote", "Which command uploads local commits to the remote?", ["git upload", "git push", "git send", "git commit -r"], 1, "git push sends commits to the remote branch."),
            ("undo", "Which command safely undoes a commit that is already pushed and shared?", ["git reset --hard", "git revert <commit>", "git rm", "git clean"], 1, "revert adds a new commit that undoes the change without rewriting history."),
            ("undo", "How do you discard unstaged changes in a file?", ["git delete file", "git restore file", "git revert file", "git push file"], 1, "git restore <file> brings back the last committed version."),
            ("undo", "What does git stash do?", ["Deletes changes", "Saves uncommitted changes aside so you can reapply them later", "Commits to a new branch", "Pushes to remote"], 1, "stash shelves work in progress; git stash pop brings it back."),
        ],
    },
    "rest-api": {
        "name": "REST APIs & HTTP",
        "learn": "https://developer.mozilla.org/en-US/docs/Web/HTTP",
        "topics": {"methods": "HTTP methods", "status": "Status codes", "auth": "Authentication & security", "design": "API design"},
        "questions": [
            ("methods", "Which HTTP method should create a new resource?", ["GET", "POST", "DELETE", "HEAD"], 1, "POST creates a new resource under a collection."),
            ("methods", "Which method is idempotent and replaces a whole resource?", ["POST", "PUT", "PATCH", "CONNECT"], 1, "PUT with the same body gives the same result however many times it runs."),
            ("methods", "Should a GET request change data on the server?", ["Yes, always", "No, GET should be safe and read-only", "Only for deletes", "Only with a body"], 1, "GET must be safe; crawlers and caches may repeat it."),
            ("status", "What does status 404 mean?", ["Server error", "Not found", "Unauthorized", "Created"], 1, "404 means the resource does not exist."),
            ("status", "Which status fits a successful POST that created something?", ["200", "201", "204", "302"], 1, "201 Created, usually with the new resource or its location."),
            ("status", "What is the difference between 401 and 403?", ["They are the same", "401: not logged in; 403: logged in but not allowed", "401: server error; 403: not found", "403 is for rate limits"], 1, "401 means missing/invalid credentials; 403 means no permission."),
            ("auth", "Where is a JWT access token usually sent?", ["In the URL", "In the Authorization: Bearer header", "In the request body of GETs", "In a cookie named jwt only"], 1, "The Authorization header keeps tokens out of URLs and logs."),
            ("auth", "Why must APIs use HTTPS?", ["It is faster", "It encrypts data so tokens and passwords cannot be read in transit", "It is needed for JSON", "Search ranking only"], 1, "HTTPS (TLS) protects data from eavesdropping and tampering."),
            ("auth", "What is CORS?", ["A database", "A browser rule controlling which origins can call your API", "An encryption method", "A status code"], 1, "CORS headers tell browsers which other sites may read your responses."),
            ("design", "Which URL is the most RESTful for one user's orders?", ["/getOrdersForUser?id=5", "/users/5/orders", "/orders/getAll/5", "/api?action=orders&user=5"], 1, "Nouns and nested resources describe the data, methods describe the action."),
            ("design", "What is the purpose of pagination in an API?", ["Security", "Returning large lists in smaller pages", "Caching", "Versioning"], 1, "Pagination keeps responses small and fast."),
            ("design", "Why version an API (e.g. /v1/)?", ["Required by HTTP", "So old clients keep working when the API changes", "For speed", "For SEO"], 1, "Versioning lets you make breaking changes without breaking existing clients."),
        ],
    },
    "linux": {
        "name": "Linux & Shell",
        "learn": "https://linuxjourney.com/",
        "topics": {"files": "Files & permissions", "processes": "Processes", "commands": "Commands & pipes", "network": "Networking commands"},
        "questions": [
            ("files", "What does chmod 755 file give the owner?", ["Read only", "Read, write and execute", "Write only", "Nothing"], 1, "7 = 4 (read) + 2 (write) + 1 (execute)."),
            ("files", "Which command shows hidden files too?", ["ls", "ls -a", "ls -h", "dir"], 1, "-a lists entries starting with a dot."),
            ("files", "Where are system configuration files usually kept?", ["/home", "/etc", "/bin", "/tmp"], 1, "/etc holds system-wide configuration."),
            ("processes", "Which command shows running processes live?", ["ls", "top", "cat", "pwd"], 1, "top (or htop) shows live CPU and memory use per process."),
            ("processes", "How do you stop a process with id 1234 gracefully?", ["kill 1234", "rm 1234", "stop -9 1234", "exit 1234"], 0, "kill sends SIGTERM by default; -9 (SIGKILL) forces it."),
            ("processes", "What does '&' at the end of a command do?", ["Runs it as root", "Runs it in the background", "Runs it twice", "Saves output"], 1, "& starts the job in the background so the shell stays free."),
            ("commands", "What does 'grep error app.log' do?", ["Deletes errors", "Prints lines containing 'error'", "Counts files", "Opens the file"], 1, "grep searches text for a pattern."),
            ("commands", "What does the pipe | do?", ["Writes to a file", "Sends one command's output as input to the next", "Runs commands in parallel", "Comments a line"], 1, "cmd1 | cmd2 feeds cmd1's output into cmd2."),
            ("commands", "What is the difference between > and >>?", ["None", "> overwrites the file, >> appends", "> appends, >> overwrites", ">> is for errors"], 1, "> truncates the file first; >> adds to the end."),
            ("network", "Which command checks if a host is reachable?", ["ping", "cd", "touch", "chmod"], 0, "ping sends ICMP echo requests."),
            ("network", "Which command can show which ports are listening?", ["ss -tulpn", "ls -l", "mkdir", "head"], 0, "ss (or netstat) lists sockets and the programs using them."),
            ("network", "Which command securely logs into a remote server?", ["ftp", "telnet", "ssh", "http"], 2, "ssh encrypts the session; telnet and ftp send data in plain text."),
        ],
    },
    "cloud-devops": {
        "name": "Cloud & DevOps",
        "learn": "https://roadmap.sh/devops",
        "topics": {"docker": "Docker & containers", "kubernetes": "Kubernetes", "cicd": "CI/CD", "cloud": "Cloud fundamentals"},
        "questions": [
            ("docker", "What is the difference between a Docker image and a container?", ["None", "An image is the template; a container is a running instance of it", "A container builds images", "Images run, containers are stored"], 1, "You build an image once and run many containers from it."),
            ("docker", "Which file describes how to build a Docker image?", ["docker.yml", "Dockerfile", "package.json", "Makefile"], 1, "A Dockerfile lists the build steps."),
            ("docker", "Why put rarely-changing steps (like installing dependencies) early in a Dockerfile?", ["Smaller logs", "Layer caching makes rebuilds faster", "Required syntax", "Security"], 1, "Docker reuses cached layers until a step changes."),
            ("kubernetes", "What is the smallest deployable unit in Kubernetes?", ["Node", "Pod", "Cluster", "Service"], 1, "A Pod wraps one or more containers that share network and storage."),
            ("kubernetes", "What does a Kubernetes Service provide?", ["Storage", "A stable network address and load balancing for pods", "Image builds", "Logging"], 1, "Pods come and go; a Service gives them a fixed endpoint."),
            ("kubernetes", "Which object keeps a set number of pod replicas running and handles rolling updates?", ["ConfigMap", "Deployment", "Secret", "Namespace"], 1, "A Deployment manages ReplicaSets and rollouts."),
            ("cicd", "What is Continuous Integration?", ["Deploying once a year", "Merging code often with automatic builds and tests", "Manual testing", "Writing documentation"], 1, "CI catches problems early by testing every change."),
            ("cicd", "Where should secrets like API keys used by a pipeline be kept?", ["In the code", "In the CI system's secret store or a vault", "In the README", "In commit messages"], 1, "Secret stores keep keys out of the repository and logs."),
            ("cicd", "What is a blue-green deployment?", ["Colour themes", "Running two environments and switching traffic to the new one", "Deleting old servers first", "Testing in production only"], 1, "Traffic moves to the new (green) version; blue stays ready for rollback."),
            ("cloud", "What does IaaS provide?", ["Finished software", "Virtual machines, storage and networks you manage", "Only email", "Only databases"], 1, "Infrastructure as a Service gives raw compute; you manage the OS and apps."),
            ("cloud", "What does auto-scaling do?", ["Backs up data", "Adds or removes servers based on load", "Encrypts disks", "Updates the OS"], 1, "Auto-scaling matches capacity to demand."),
            ("cloud", "Why deploy across multiple availability zones?", ["Lower cost", "If one data centre fails, the app keeps running", "Faster builds", "Required by law"], 1, "Spreading across zones gives high availability."),
        ],
    },
    "testing": {
        "name": "Software Testing",
        "learn": "https://www.guru99.com/software-testing.html",
        "topics": {"types": "Testing types & levels", "design": "Test case design", "bugs": "Bug life cycle & reporting", "automation": "Test automation"},
        "questions": [
            ("types", "Which testing checks the smallest pieces of code in isolation?", ["System testing", "Unit testing", "Acceptance testing", "Load testing"], 1, "Unit tests check single functions or classes."),
            ("types", "What is regression testing?", ["Testing new features only", "Re-testing to make sure changes did not break existing features", "Testing performance", "Testing UI colours"], 1, "Regression tests catch old features that broke after a change."),
            ("types", "Black-box testing is based on:", ["The source code", "Requirements and behaviour, without looking at code", "Database design", "Developer notes"], 1, "Black-box testers check inputs and outputs only."),
            ("design", "An age field accepts 18 to 60. Which values does boundary value analysis test?", ["20 and 40", "17, 18, 60, 61", "Only 18", "0 and 100"], 1, "Test just below, on, and just above each boundary."),
            ("design", "What is equivalence partitioning?", ["Testing every value", "Dividing inputs into groups that should behave the same and testing one from each", "Pair programming", "Splitting teams"], 1, "One value per partition covers the whole group."),
            ("design", "What must a good test case include?", ["Only the title", "Steps, test data and expected result", "Developer name", "Screenshots only"], 1, "Without an expected result you cannot decide pass or fail."),
            ("bugs", "What is the difference between severity and priority?", ["Same thing", "Severity is impact on the system; priority is how soon to fix", "Priority is impact; severity is time", "Only severity matters"], 1, "A typo on the home page can be low severity but high priority."),
            ("bugs", "What should a bug report include first?", ["Who to blame", "Steps to reproduce, expected vs actual result, environment", "Only a screenshot", "A fix"], 1, "Clear reproduction steps let developers find the cause."),
            ("bugs", "When is a bug moved to 'Closed'?", ["When reported", "After the tester verifies the fix works", "When the developer starts work", "After a week"], 1, "Testers retest the fix before closing."),
            ("automation", "Which tool is widely used to automate web browser tests?", ["Selenium", "Photoshop", "Excel", "Jira"], 0, "Selenium (and Playwright/Cypress) drive real browsers."),
            ("automation", "Which tests are the best candidates for automation?", ["One-time exploratory tests", "Repetitive regression tests run on every release", "Usability opinions", "Tests that change daily"], 1, "Stable, repeated tests give the most value when automated."),
            ("automation", "What is the Page Object Model?", ["A database model", "A design pattern that keeps page locators and actions in classes", "A page layout", "An HTML tag"], 1, "POM reduces duplication and makes UI tests easier to maintain."),
        ],
    },
    "data-analysis": {
        "name": "Data Analysis (Excel, Stats & Pandas)",
        "learn": "https://www.kaggle.com/learn",
        "topics": {"excel": "Excel & spreadsheets", "stats": "Statistics basics", "viz": "Data visualisation", "pandas": "Pandas"},
        "questions": [
            ("excel", "Which Excel function looks up a value in the first column of a range and returns a value from another column?", ["SUMIF", "VLOOKUP", "COUNT", "CONCAT"], 1, "VLOOKUP (or the newer XLOOKUP) finds a row by key."),
            ("excel", "What is a Pivot Table used for?", ["Drawing charts only", "Summarising and grouping large data quickly", "Spell check", "Protecting sheets"], 1, "Pivot tables group, sum and count data without formulas."),
            ("excel", "What does the $ in =$A$1 do?", ["Formats as currency", "Keeps the reference fixed when the formula is copied", "Hides the cell", "Makes it bold"], 1, "$ makes the column and row absolute."),
            ("stats", "Which measure is least affected by extreme outliers?", ["Mean", "Median", "Range", "Sum"], 1, "The median is the middle value, so a few extreme values barely move it."),
            ("stats", "A correlation of -0.9 means:", ["No relationship", "A strong negative relationship", "A weak positive relationship", "One causes the other"], 1, "Close to -1 means as one rises the other falls; correlation is not causation."),
            ("stats", "What does standard deviation measure?", ["The average", "How spread out values are around the mean", "The most common value", "Sample size"], 1, "A larger standard deviation means more spread."),
            ("viz", "Which chart is best to show a trend over months?", ["Pie chart", "Line chart", "Scatter of categories", "Table"], 1, "Line charts show change over time clearly."),
            ("viz", "Which chart is best to compare sales across 6 regions?", ["Bar chart", "Pie chart with 3D", "Line chart", "Area map only"], 0, "Bars make it easy to compare values across categories."),
            ("viz", "Why should a bar chart's value axis start at zero?", ["Looks nicer", "Otherwise differences look bigger than they are", "Excel requires it", "To save space"], 1, "Bar length encodes the value, so a cut axis misleads."),
            ("pandas", "How do you read a CSV file into a pandas DataFrame?", ["pd.open('f.csv')", "pd.read_csv('f.csv')", "pd.load('f.csv')", "pd.csv('f.csv')"], 1, "pd.read_csv loads a CSV into a DataFrame."),
            ("pandas", "Which method shows the number of missing values per column?", ["df.missing()", "df.isnull().sum()", "df.count_na()", "df.empty()"], 1, "isnull() marks NaNs; sum() counts them per column."),
            ("pandas", "What does df.groupby('city')['sales'].sum() return?", ["Total sales overall", "Total sales for each city", "Number of cities", "The first city"], 1, "groupby splits by city, then sums sales per group."),
        ],
    },
    "machine-learning": {
        "name": "Machine Learning",
        "learn": "https://developers.google.com/machine-learning/crash-course",
        "topics": {"basics": "ML basics", "evaluation": "Model evaluation", "fitting": "Overfitting & validation", "algorithms": "Common algorithms"},
        "questions": [
            ("basics", "Predicting house prices from features is which kind of problem?", ["Classification", "Regression", "Clustering", "Reinforcement"], 1, "Predicting a continuous number is regression."),
            ("basics", "Grouping customers with no labels is:", ["Supervised learning", "Unsupervised learning", "Regression", "Labelling"], 1, "Without labels, clustering finds groups by similarity."),
            ("basics", "Why scale features (e.g. standardisation) before training many models?", ["To add data", "So features with large ranges do not dominate", "To remove labels", "It is never needed"], 1, "Distance- and gradient-based models are sensitive to feature scale."),
            ("evaluation", "For fraud detection where frauds are 1% of data, why is accuracy misleading?", ["It is always 100%", "Predicting 'not fraud' every time gives 99% accuracy", "Accuracy cannot be computed", "It ignores the test set"], 1, "With imbalanced data, use precision, recall, F1 or PR-AUC."),
            ("evaluation", "Recall measures:", ["Correct positives out of predicted positives", "Correct positives out of all actual positives", "Overall accuracy", "Training speed"], 1, "Recall = TP / (TP + FN): how many real positives you caught."),
            ("evaluation", "Which metric is common for regression models?", ["F1 score", "RMSE", "Precision", "ROC-AUC"], 1, "Root mean squared error measures average prediction error."),
            ("fitting", "High training accuracy but low test accuracy suggests:", ["Underfitting", "Overfitting", "Perfect model", "Data leakage is impossible"], 1, "The model memorised training data instead of learning patterns."),
            ("fitting", "Which helps reduce overfitting?", ["More model complexity", "Regularisation and more training data", "Training longer only", "Removing the test set"], 1, "Regularisation penalises complexity; more data improves generalisation."),
            ("fitting", "What is k-fold cross-validation for?", ["Faster training", "A more reliable estimate of performance on unseen data", "Labelling data", "Feature scaling"], 1, "Each fold takes a turn as the validation set."),
            ("algorithms", "Which algorithm is commonly used for binary classification despite its name?", ["Linear regression", "Logistic regression", "K-means", "PCA"], 1, "Logistic regression outputs a probability for a class."),
            ("algorithms", "What does a random forest combine?", ["Many linear models", "Many decision trees trained on random samples", "Neural network layers", "Clusters"], 1, "Averaging many varied trees reduces variance."),
            ("algorithms", "What is PCA used for?", ["Classification", "Reducing the number of features while keeping most variance", "Clustering only", "Labelling"], 1, "PCA projects data onto fewer directions of maximum variance."),
        ],
    },
    "networking-security": {
        "name": "Networking & Cyber Security",
        "learn": "https://owasp.org/www-project-top-ten/",
        "topics": {"networking": "Networking basics", "web": "Web vulnerabilities", "crypto": "Encryption & authentication", "practice": "Security practices"},
        "questions": [
            ("networking", "What does DNS do?", ["Encrypts traffic", "Translates domain names into IP addresses", "Assigns MAC addresses", "Blocks viruses"], 1, "DNS maps names like example.com to IP addresses."),
            ("networking", "Which port does HTTPS use by default?", ["21", "80", "443", "22"], 2, "HTTPS uses 443; HTTP uses 80; SSH uses 22."),
            ("networking", "TCP differs from UDP because TCP:", ["Is faster always", "Guarantees ordered, reliable delivery", "Has no connection", "Is only for video"], 1, "TCP retransmits and orders packets; UDP does not."),
            ("web", "SQL injection is best prevented by:", ["Hiding the database", "Parameterised queries / prepared statements", "Using longer passwords", "Disabling JavaScript"], 1, "Parameters keep user input as data, never as SQL code."),
            ("web", "Cross-site scripting (XSS) happens when:", ["A server crashes", "Untrusted input is shown on a page without escaping, so scripts run", "Passwords are weak", "Ports are open"], 1, "Escape output and use a Content Security Policy."),
            ("web", "What does CSRF trick a logged-in user's browser into doing?", ["Downloading malware", "Sending an unwanted request to a site where they are logged in", "Showing ads", "Changing DNS"], 1, "CSRF tokens and SameSite cookies prevent it."),
            ("crypto", "How should passwords be stored?", ["Plain text", "Encrypted with a shared key", "Hashed with a slow salted algorithm like bcrypt or Argon2", "Base64 encoded"], 2, "Slow salted hashes resist cracking if the database leaks."),
            ("crypto", "Asymmetric encryption uses:", ["One shared key", "A public key and a private key", "No keys", "Only passwords"], 1, "Data encrypted with the public key is decrypted with the private key."),
            ("crypto", "What does multi-factor authentication add?", ["A longer password", "A second proof such as an OTP or device, beyond the password", "Faster login", "Encryption"], 1, "MFA stops attackers who only stole the password."),
            ("practice", "What is phishing?", ["A firewall rule", "Fake messages that trick people into giving data or clicking malicious links", "A type of encryption", "A backup method"], 1, "Check the sender and link before entering any details."),
            ("practice", "What is the principle of least privilege?", ["Everyone is admin", "Give users and services only the access they need", "Share passwords in teams", "Disable logging"], 1, "Less access means less damage if an account is compromised."),
            ("practice", "What does a firewall do?", ["Speeds up internet", "Allows or blocks network traffic based on rules", "Stores passwords", "Scans emails only"], 1, "Firewalls filter traffic by IP, port and protocol."),
        ],
    },
}

# Three more questions per subject (ids 13-15), so every test has 15 questions: one minute each.
EXTRA = {
    "html-css": [
        ("semantics", "Which element holds content related to, but separate from, the main content, like a sidebar?", ["<aside>", "<section>", "<footer>", "<details>"], 0, "<aside> marks side content such as sidebars or callouts."),
        ("forms", "Which input type should be used for an email address?", ["text", "email", "mail", "string"], 1, "type=\"email\" shows the right phone keyboard and checks the format."),
        ("layout", "What does 'gap: 16px' do in a flex or grid container?", ["Adds an outer margin", "Adds space between the items", "Adds padding inside each item", "Sets the border width"], 1, "gap sets the spacing between rows and columns of items."),
    ],
    "javascript": [
        ("types", "What does Boolean('0') return?", ["false", "true", "0", "undefined"], 1, "Any non-empty string is truthy, even '0'."),
        ("functions", "What is a pure function?", ["A function with no parameters", "Same input always gives the same output, with no side effects", "A function inside a class", "Any arrow function"], 1, "Pure functions are predictable and easy to test."),
        ("async", "What does 'await' do inside an async function?", ["Freezes the whole browser", "Pauses only that function until the promise settles", "Starts a new thread", "Cancels the promise"], 1, "Other code keeps running; only this async function waits."),
    ],
    "react": [
        ("components", "What is JSX?", ["A database", "HTML-like syntax that compiles to JavaScript", "A CSS framework", "A testing tool"], 1, "JSX is turned into React.createElement calls (or similar) at build time."),
        ("state", "When is useMemo useful?", ["To store DOM references", "To skip recalculating an expensive value when its inputs have not changed", "To fetch data", "To create context"], 1, "useMemo caches a computed value between renders."),
        ("effects", "What happens if useEffect has no dependency array at all?", ["It runs once", "It runs after every render", "It never runs", "It runs before rendering"], 1, "Without the array, the effect runs after each render."),
    ],
    "python": [
        ("types", "What does 'hello'[1:4] return?", ["'hel'", "'ell'", "'ello'", "'hell'"], 1, "Slicing takes index 1 up to, but not including, index 4."),
        ("functions", "What does 'lambda' create?", ["A class", "A small anonymous function", "A loop", "A module"], 1, "lambda x: x * 2 is a one-line function without a name."),
        ("oop", "What does the @staticmethod decorator mean?", ["The method receives the instance as self", "The method receives neither self nor cls", "The method cannot be called", "The method is private"], 1, "A static method is a plain function kept inside the class namespace."),
    ],
    "java": [
        ("oop", "What is an abstract class?", ["A class with only static methods", "A class that cannot be instantiated and may have abstract methods", "A final class", "Another name for an interface"], 1, "Subclasses must implement its abstract methods."),
        ("collections", "What is the main difference between ArrayList and LinkedList?", ["There is none", "ArrayList has fast index access; LinkedList has fast inserts and removals at the ends", "LinkedList is synchronised", "ArrayList cannot hold objects"], 1, "ArrayList is backed by an array; LinkedList by linked nodes."),
        ("exceptions", "If the try block returns a value, does the finally block run?", ["No, it is skipped", "Yes, it runs before the method returns", "Only when there is an error", "It causes a compile error"], 1, "finally runs on every exit path from try."),
    ],
    "sql": [
        ("basics", "Which clause sorts the result rows?", ["SORT BY", "ORDER BY", "GROUP BY", "ARRANGE BY"], 1, "ORDER BY col ASC/DESC sorts the output."),
        ("joins", "What is a self join used for?", ["Joining a table to itself, e.g. employees and their managers", "Joining two databases", "Deleting duplicates", "Creating an index"], 0, "Give the table two aliases and join them on the related columns."),
        ("aggregation", "Which function returns the highest value in a column?", ["TOP()", "MAX()", "HIGH()", "LIMIT()"], 1, "MAX() returns the largest value; MIN() the smallest."),
    ],
    "dsa": [
        ("complexity", "What is the extra space used by an algorithm that copies an input array of size n?", ["O(1)", "O(n)", "O(log n)", "O(n^2)"], 1, "The copy needs memory proportional to n."),
        ("searching", "What is the worst-case time complexity of quick sort?", ["O(n log n)", "O(n^2)", "O(n)", "O(log n)"], 1, "Bad pivots, such as sorted input with the first element as pivot, give n^2."),
        ("linear", "Which data structure checks balanced brackets like '({[]})'?", ["Queue", "Stack", "Hash map", "Tree"], 1, "Push opening brackets and pop to match each closing one."),
    ],
    "git": [
        ("basics", "What does git log show?", ["Staged files", "The commit history", "Remote branches only", "Git settings"], 1, "git log lists commits, newest first."),
        ("branching", "What is a fast-forward merge?", ["A merge with conflicts", "Moving the branch pointer ahead because there are no diverging commits", "Deleting a branch", "A force push"], 1, "No merge commit is needed when history did not split."),
        ("remote", "What does git clone do?", ["Creates a branch", "Copies a remote repository to your computer", "Uploads your code", "Deletes the remote"], 1, "clone downloads the full repository with its history."),
    ],
    "rest-api": [
        ("methods", "Which HTTP method is meant for partial updates?", ["PUT", "PATCH", "POST", "GET"], 1, "PATCH changes only the fields you send."),
        ("status", "What does status 500 mean?", ["Bad request", "Internal server error", "Not found", "Too many requests"], 1, "5xx codes mean the server failed, not the client."),
        ("auth", "Why should passwords never be sent in a URL query string?", ["URLs are too short", "URLs end up in logs, browser history and proxies", "Servers cannot read them", "It breaks JSON"], 1, "Send secrets in the request body or headers over HTTPS."),
    ],
    "linux": [
        ("files", "Which command changes the owner of a file?", ["chmod", "chown", "touch", "mv"], 1, "chown user:group file changes ownership; chmod changes permissions."),
        ("processes", "Which command lists all processes with details?", ["ps aux", "ls -p", "proc", "jobs -all"], 0, "ps aux shows every process with its user, CPU and memory."),
        ("commands", "Which command shows the last 20 lines of a log file?", ["head -n 20 file", "tail -n 20 file", "cat -20 file", "less -20 file"], 1, "tail shows the end of a file; tail -f follows new lines."),
    ],
    "cloud-devops": [
        ("docker", "What does a Docker volume provide?", ["A faster CPU", "Data that survives after the container is removed", "Networking", "Image builds"], 1, "Volumes keep data outside the container's own filesystem."),
        ("kubernetes", "What is kubectl?", ["A container runtime", "The command-line tool to manage a Kubernetes cluster", "A cloud provider", "A YAML linter"], 1, "kubectl get, apply, logs and describe are everyday commands."),
        ("cicd", "What is Continuous Deployment?", ["Manual releases", "Every change that passes the pipeline goes to production automatically", "Nightly backups", "Code review"], 1, "Continuous Delivery stops before production; Continuous Deployment goes all the way."),
    ],
    "testing": [
        ("types", "What is smoke testing?", ["Testing under heavy load", "A quick check that the main features work before deeper testing", "Security testing", "Testing old browsers"], 1, "If the smoke test fails, the build is not worth testing further."),
        ("design", "What is a negative test case?", ["A test that fails", "A test with invalid input to check the system handles it correctly", "A deleted test", "A test without steps"], 1, "For example, letters in a phone number field should show an error."),
        ("bugs", "What should you do with a bug you cannot reproduce?", ["Delete it", "Record the environment, logs and steps tried, and keep watching for it", "Mark it fixed", "Ignore it"], 1, "Intermittent bugs need evidence so they can be found later."),
    ],
    "data-analysis": [
        ("excel", "Which Excel function counts cells that meet a condition?", ["COUNT", "COUNTIF", "SUM", "LEN"], 1, "=COUNTIF(A:A, \"Pune\") counts cells equal to Pune."),
        ("stats", "What is the mode of 2, 3, 3, 5, 7?", ["3", "4", "5", "2"], 0, "The mode is the value that appears most often."),
        ("viz", "Which chart best shows the relationship between two numeric variables?", ["Pie chart", "Scatter plot", "Bar chart", "Donut chart"], 1, "Each point is one row; patterns show correlation."),
    ],
    "machine-learning": [
        ("basics", "What is a label in supervised learning?", ["An input feature", "The correct output the model learns to predict", "A column name", "A cluster id"], 1, "Training pairs inputs (features) with known outputs (labels)."),
        ("evaluation", "What does a confusion matrix show?", ["Training time", "Counts of true and false positives and negatives", "Feature importance", "The learning rate"], 1, "Precision, recall and accuracy are all computed from it."),
        ("fitting", "Why keep a test set that is never used in training?", ["To save memory", "To get an honest estimate of performance on new data", "To speed up training", "Python requires it"], 1, "Data the model has seen gives an over-optimistic score."),
    ],
    "networking-security": [
        ("networking", "What does DHCP do?", ["Translates domain names", "Automatically gives IP addresses to devices on a network", "Encrypts traffic", "Blocks ports"], 1, "DHCP hands out IP address, gateway and DNS settings."),
        ("web", "Which HTTP header helps stop XSS by limiting where scripts can load from?", ["Content-Security-Policy", "Accept", "Cache-Control", "Content-Length"], 0, "A strict CSP blocks injected inline and third-party scripts."),
        ("crypto", "How is hashing different from encryption?", ["They are the same", "Hashing is one-way; encryption can be reversed with a key", "Encryption is one-way", "Hashing needs a key"], 1, "Passwords are hashed; data you must read back is encrypted."),
    ],
}
for _sid, _qs in EXTRA.items():
    SUBJECTS[_sid]["questions"].extend(_qs)

from app.assessment_bank_general import ROLES_GENERAL, SUBJECTS_GENERAL  # noqa: E402  (non-IT subjects and roles)

SUBJECTS.update(SUBJECTS_GENERAL)

# Extra questions so retakes get different ones: each test draws 15 of the subject's questions (see routers/assessments.py).
# They are appended after the existing ones, so existing question ids never change.
from app import assessment_more_a, assessment_more_b, assessment_more_c, assessment_more_d, assessment_more_e  # noqa: E402

for _m in (assessment_more_a, assessment_more_b, assessment_more_c, assessment_more_d, assessment_more_e):
    for _sid, _qs in _m.MORE.items():
        SUBJECTS[_sid]["questions"].extend(_qs)

ROLES = [
    {"id": "frontend", "name": "Frontend Developer", "subjects": ["html-css", "javascript", "react", "git", "rest-api"]},
    {"id": "backend", "name": "Backend Developer", "subjects": ["python", "java", "sql", "rest-api", "dsa", "git", "linux"]},
    {"id": "fullstack", "name": "Full Stack Developer", "subjects": ["html-css", "javascript", "react", "python", "sql", "rest-api", "git"]},
    {"id": "python-dev", "name": "Python Developer", "subjects": ["python", "dsa", "sql", "rest-api", "git"]},
    {"id": "java-dev", "name": "Java Developer", "subjects": ["java", "dsa", "sql", "rest-api", "git"]},
    {"id": "software-engineer", "name": "Software Engineer (Fresher)", "subjects": ["dsa", "python", "java", "sql", "git"]},
    {"id": "data-analyst", "name": "Data Analyst", "subjects": ["data-analysis", "sql", "python"]},
    {"id": "data-scientist", "name": "Data Scientist / ML Engineer", "subjects": ["machine-learning", "python", "data-analysis", "sql"]},
    {"id": "devops", "name": "DevOps / Cloud Engineer", "subjects": ["cloud-devops", "linux", "git", "networking-security"]},
    {"id": "qa", "name": "QA / Software Tester", "subjects": ["testing", "sql", "rest-api", "git"]},
    {"id": "security", "name": "Cyber Security Analyst", "subjects": ["networking-security", "linux", "rest-api"]},
]
# Other job titles people search for, so a search for any profile lands on the closest role.
ROLE_KEYWORDS = {
    "frontend": "front end ui developer web developer web designer react developer javascript developer angular vue html css",
    "backend": "back end server side api developer node nodejs django flask spring golang php",
    "fullstack": "full stack mern mean web developer software developer web application",
    "python-dev": "python django flask fastapi automation scripting",
    "java-dev": "java spring boot j2ee jvm android",
    "software-engineer": "software developer sde programmer coder fresher engineer trainee associate engineer computer science it",
    "data-analyst": "data analytics business analyst bi power bi tableau excel reporting mis analyst",
    "data-scientist": "data science machine learning ml ai artificial intelligence deep learning nlp analyst",
    "devops": "devops cloud aws azure gcp sre site reliability infrastructure system administrator sysadmin kubernetes docker ci cd",
    "qa": "qa tester testing quality assurance automation tester selenium manual tester sdet",
    "security": "cyber security cybersecurity infosec ethical hacker penetration tester soc analyst network security",
}
for _r in ROLES:
    _r["keywords"] = ROLE_KEYWORDS.get(_r["id"], "")
ROLES.extend(ROLES_GENERAL)
ROLE_BY_ID = {r["id"]: r for r in ROLES}

# Flat lookup: question id -> question dict
QUESTIONS = {}
for _sid, _s in SUBJECTS.items():
    for _n, (_topic, _text, _opts, _ans, _why) in enumerate(_s["questions"], 1):
        assert _topic in _s["topics"] and len(_opts) == 4 and 0 <= _ans < 4, f"bad question {_sid}-{_n}"
        QUESTIONS[f"{_sid}-{_n}"] = {"id": f"{_sid}-{_n}", "subject": _sid, "topic": _topic, "text": _text, "options": _opts, "answer": _ans, "explain": _why}
for _r in ROLES:
    assert all(s in SUBJECTS for s in _r["subjects"]), _r["id"]


def subject_question_ids(subject: str) -> list:
    return [q for q in QUESTIONS if QUESTIONS[q]["subject"] == subject]
