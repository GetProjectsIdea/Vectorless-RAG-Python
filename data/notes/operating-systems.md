# Operating Systems: Unit Notes

<!-- page 1 -->
## 1 Processes and Threads

A process is a program in execution. It has its own address space, a program counter, registers, open files and a stack. The operating system keeps all of this in a process control block (PCB), which is saved and restored on every context switch.

### 1.1 Process States

A process moves between five states: new, ready, running, waiting (blocked) and terminated. A ready process is waiting only for the CPU. A waiting process is waiting for an event such as disk I/O to finish. The short-term scheduler moves processes from ready to running, and an interrupt or a time-slice expiry moves the running process back to ready.

### 1.2 Threads

A thread is the smallest unit of CPU scheduling. Threads of the same process share code, data and open files but each thread has its own stack and registers. Creating a thread is cheaper than creating a process, and switching between threads of one process does not require changing the address space. User-level threads are managed by a library, while kernel-level threads are known to and scheduled by the kernel.

<!-- page 2 -->
## 2 CPU Scheduling

The scheduler decides which ready process gets the CPU next. Common goals are high CPU utilisation, high throughput, low turnaround time, low waiting time and low response time.

### 2.1 FCFS and SJF

First-Come, First-Served (FCFS) runs processes in arrival order. It is simple but suffers from the convoy effect, where short jobs wait behind one long job. Shortest Job First (SJF) picks the process with the smallest next CPU burst and gives the minimum average waiting time, but it needs burst lengths in advance and can starve long jobs. The preemptive version of SJF is called Shortest Remaining Time First (SRTF).

<!-- page 3 -->
### 2.2 Round Robin

Round Robin gives every process a fixed time quantum, for example 10 ms, in a circular queue. If the burst is not finished when the quantum expires, the process is preempted and placed at the back of the ready queue. A very large quantum makes Round Robin behave like FCFS, and a very small quantum causes too many context switches. Round Robin gives good response time for interactive systems.

### 2.3 Priority Scheduling

Each process gets a priority number and the CPU goes to the highest priority process. Low priority processes may never run, which is called starvation. The usual fix is aging: the priority of a process is gradually increased the longer it waits in the ready queue.

<!-- page 4 -->
## 3 Deadlocks

A deadlock is a situation in which a set of processes are blocked forever because each one holds a resource and waits for a resource held by another process in the set.

### 3.1 Coffman Conditions

A deadlock can happen only if four conditions hold at the same time: mutual exclusion, hold and wait, no preemption and circular wait. Breaking any one of the four prevents deadlock. For example, ordering all resource types and requesting them only in increasing order removes circular wait.

### 3.2 Banker's Algorithm

The Banker's algorithm by Dijkstra is a deadlock avoidance method. Every process declares its maximum need in advance. Before granting a request, the system checks whether the resulting state is safe, which means there is at least one order in which every process can finish using the available resources plus the resources released by earlier processes. If the state would be unsafe, the request has to wait.

<!-- page 5 -->
### 3.3 Detection and Recovery

If the system allows deadlocks, it must detect them. With single instances of each resource, a cycle in the wait-for graph means a deadlock. Recovery options are terminating one or more processes in the cycle or preempting resources and rolling a victim process back to a safe checkpoint.

## 4 Memory Management

Memory management keeps track of which parts of main memory are in use and maps logical addresses produced by the CPU to physical addresses using the memory management unit (MMU).

### 4.1 Paging

Paging divides logical memory into fixed-size pages and physical memory into frames of the same size. A page table maps every page number to a frame number. Paging removes external fragmentation but can cause internal fragmentation in the last page. A translation lookaside buffer (TLB) caches recent page table entries so most address translations avoid an extra memory access.

<!-- page 6 -->
### 4.2 Segmentation

Segmentation splits a program into logical units such as code, stack and heap. Each segment has a base and a limit stored in the segment table. Segments have different sizes, so segmentation can suffer from external fragmentation, which is reduced by compaction.

### 4.3 Virtual Memory and Page Replacement

Virtual memory lets a process run even when only part of it is in main memory. When a page that is not in memory is referenced, a page fault occurs and the operating system loads the page from disk. If no frame is free, a page replacement algorithm chooses a victim. FIFO replaces the oldest page and can show Belady's anomaly, where adding frames increases page faults. LRU replaces the page that has not been used for the longest time. The optimal algorithm replaces the page that will not be used for the longest time in future and is used as a benchmark. Thrashing happens when a process spends more time paging than executing.

<!-- page 7 -->
## 5 File Systems

A file system organises data on disk as files and directories and stores metadata such as size, owner, permissions and timestamps.

### 5.1 Allocation Methods

Contiguous allocation stores a file in consecutive blocks and gives fast sequential and direct access but causes external fragmentation. Linked allocation stores a pointer to the next block inside each block, so there is no external fragmentation but direct access is slow. Indexed allocation keeps all block pointers of a file in an index block, as Unix inodes do.

### 5.2 Disk Scheduling

Disk scheduling orders pending I/O requests to reduce seek time. SSTF serves the request closest to the current head position. SCAN, also called the elevator algorithm, moves the head from one end of the disk to the other and serves requests on the way, then reverses. C-SCAN returns to the start without serving requests, which gives more uniform waiting time.
