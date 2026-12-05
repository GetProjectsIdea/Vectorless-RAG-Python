# Database Management Systems: Revision Notes

<!-- page 1 -->
## 1 Data Models and Keys

A database management system stores data and lets many users query and update it safely. The relational model stores data in tables called relations, where each row is a tuple and each column is an attribute.

### 1.1 Keys

A super key is any set of attributes that uniquely identifies a tuple. A candidate key is a minimal super key. The primary key is the candidate key chosen by the designer, and it cannot be NULL. A foreign key is an attribute in one table that refers to the primary key of another table and enforces referential integrity.

### 1.2 ER Model

An entity-relationship (ER) diagram shows entities as rectangles, attributes as ovals and relationships as diamonds. Cardinality can be one-to-one, one-to-many or many-to-many. A weak entity has no key of its own and is identified through its owner entity.

<!-- page 2 -->
## 2 SQL

SQL is the standard language for relational databases. DDL commands such as CREATE, ALTER and DROP define structure, while DML commands such as SELECT, INSERT, UPDATE and DELETE work with the data.

### 2.1 Joins

An inner join returns rows that have matching values in both tables. A left outer join returns all rows from the left table and NULLs where the right table has no match. A full outer join keeps unmatched rows from both sides. A self join joins a table with itself, for example to find each employee's manager.

### 2.2 Aggregates and GROUP BY

Aggregate functions COUNT, SUM, AVG, MIN and MAX summarise many rows into one value. GROUP BY forms groups of rows with the same value, and HAVING filters groups after aggregation, while WHERE filters individual rows before grouping.

<!-- page 3 -->
## 3 Normalization

Normalization organises tables to reduce redundancy and avoid insertion, update and deletion anomalies. It is based on functional dependencies: X determines Y if two tuples that agree on X must also agree on Y.

### 3.1 1NF, 2NF and 3NF

A table is in first normal form (1NF) if every attribute holds atomic values with no repeating groups. Second normal form (2NF) also requires that no non-key attribute depends on only part of a composite candidate key, so partial dependencies are removed. Third normal form (3NF) additionally removes transitive dependencies, where a non-key attribute depends on another non-key attribute.

<!-- page 4 -->
### 3.2 BCNF

Boyce-Codd normal form (BCNF) is stricter than 3NF: for every non-trivial functional dependency X determines Y, X must be a super key. Every BCNF table is in 3NF, but decomposing into BCNF may not preserve all dependencies, so designers sometimes stop at 3NF.

## 4 Transactions

A transaction is a logical unit of work, such as transferring money between two bank accounts, that must either complete fully or have no effect at all.

### 4.1 ACID Properties

Atomicity means all or nothing. Consistency means a transaction takes the database from one valid state to another. Isolation means concurrent transactions do not see each other's partial results. Durability means that once a transaction commits, its changes survive crashes, usually because they are written to a log first.

<!-- page 5 -->
### 4.2 Concurrency Control

Two-phase locking (2PL) has a growing phase, where a transaction only acquires locks, and a shrinking phase, where it only releases them. 2PL guarantees conflict serializability. Strict 2PL holds all exclusive locks until commit, which avoids cascading rollbacks. Timestamp ordering is an alternative that orders conflicting operations by transaction start time.

### 4.3 Recovery

The write-ahead logging rule says the log record of a change must reach stable storage before the changed data page. After a crash, the recovery manager redoes committed transactions and undoes uncommitted ones using the log. Checkpoints limit how much of the log has to be scanned.

<!-- page 6 -->
## 5 Indexing

An index speeds up lookups on a column at the cost of extra storage and slower writes.

### 5.1 B+ Trees

A B+ tree is a balanced search tree where all records or record pointers are stored in the leaf nodes, and the leaves are linked for fast range queries. Internal nodes only store keys that guide the search. Because the tree is shallow and wide, a lookup needs only a few disk reads even for millions of rows.

### 5.2 Hashing

Hash indexes apply a hash function to the search key to find the bucket directly. They are excellent for equality searches but cannot answer range queries. Extendible hashing grows the directory when buckets overflow instead of rebuilding the whole index.
