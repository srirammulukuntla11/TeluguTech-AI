import assert from "node:assert/strict";
import { loadImprovedDataset, parseImprovedJsonlContent } from "../src/lib/dataset";
import { retrieveRelevantExamples } from "../src/lib/retrieval";

console.log("1. Testing JSONL parser resilience on malformed records...");
const sampleMalformed = [
  JSON.stringify({ enhanced_prompt: "What is Python?", enhanced_completion: "Python is a language." }),
  "{broken json line",
  "   ",
  JSON.stringify([1, 2, 3]),
  JSON.stringify({ prompt: "Missing completion" }),
  JSON.stringify({ instruction: "Explain SQL", response: "SQL queries databases." }),
].join("\n");

const parsedSample = parseImprovedJsonlContent(sampleMalformed, "malformed-test");
assert.equal(parsedSample.totalLines, 6);
assert.equal(parsedSample.validRecords, 2);
assert.equal(parsedSample.invalidLines, 4);
assert.equal(parsedSample.records[1].promptField, "instruction");
assert.equal(parsedSample.records[1].completionField, "response");
console.log("   PASS: Malformed JSONL lines skipped safely without crashing.");

console.log("2. Loading actual improved dataset...");
const dataset = loadImprovedDataset();
console.log(`   Loaded ${dataset.validRecords} valid records (${dataset.invalidLines} invalid) from ${dataset.filePath}`);
assert.equal(dataset.validRecords, 1000);
assert.equal(dataset.invalidLines, 0);
assert.ok(dataset.filePath.includes("telugu_eng_cs_tutorials.jsonl"));
console.log("   PASS: Improved dataset loaded cleanly.");

console.log("3. Testing retrieval & language-aware regression suites...");
const queries = [
  { label: "Java OOP", q: "Explain OOP in Java", expectSupported: true, expectKeyword: "java" },
  { label: "Java OOP (Q)", q: "What is OOP in Java?", expectSupported: true, expectKeyword: "java" },
  { label: "Java Encapsulation", q: "Explain encapsulation in Java", expectSupported: true, expectKeyword: "encapsulation" },
  { label: "Java Abstraction", q: "Explain abstraction and abstract class in Java", expectSupported: true, expectKeyword: "abstract" },
  { label: "Java Polymorphism", q: "Explain polymorphism in Java", expectSupported: true, expectKeyword: "polymorphism" },
  { label: "Python Loops", q: "Explain Python loops.", expectSupported: true, expectKeyword: "loop" },
  { label: "SQL Joins", q: "Explain SQL joins.", expectSupported: true, expectKeyword: "join" },
  { label: "DSA", q: "What is a Stack and Queue?", expectSupported: true, expectKeyword: "stack" },
  { label: "AI/ML", q: "Explain Machine Learning in simple words.", expectSupported: true, expectKeyword: "learning" },
  { label: "Telugu Dict", q: "పైథాన్ లో డిక్షనరీ అంటే ఏమిటి?", expectSupported: true, expectKeyword: "python" },
  { label: "Telugu Java OOP", q: "జావాలో OOP అంటే ఏమిటి?", expectSupported: true, expectKeyword: "java" },
  { label: "Tenglish SQL Join", q: "SQL lo INNER JOIN ela work avtundi?", expectSupported: true, expectKeyword: "join" },
  { label: "Tenglish Java Inh", q: "Java lo inheritance ante emiti?", expectSupported: true, expectKeyword: "inheritance" },
  { label: "Out-of-Scope", q: "How do I bake a chocolate birthday cake at home?", expectSupported: false, expectKeyword: "" },
];

for (const testCase of queries) {
  const res = retrieveRelevantExamples(testCase.q, 5, dataset);
  console.log(
    `   [${testCase.label}] supported=${res.hasRelevantSupport} topScore=${res.topScore} top3=${res.examples
      .slice(0, 3)
      .map((e) => `#${e.recordNumber}(${e.score}:${e.title.slice(0, 32)})`)
      .join(", ")}`
  );
  assert.equal(
    res.hasRelevantSupport,
    testCase.expectSupported,
    `Expected hasRelevantSupport=${testCase.expectSupported} for "${testCase.q}"`
  );
  if (testCase.expectSupported) {
    assert.ok(res.examples.length > 0 && res.examples.length <= 5);
    const top3Text = res.examples
      .slice(0, 3)
      .map((e) => `${e.title} ${e.promptExcerpt} ${e.completionExcerpt}`.toLowerCase())
      .join(" ");
    assert.ok(
      top3Text.includes(testCase.expectKeyword),
      `Expected keyword "${testCase.expectKeyword}" in top 3 retrieved results for "${testCase.q}"`
    );
  } else {
    assert.equal(res.examples.length, 0);
  }
}

// Explicit regression assertions
console.log("4. Verifying strict Java OOP, Python loops, and SQL joins regressions...");
for (const javaQuery of ["Explain OOP in Java", "What is OOP in Java?", "జావాలో OOP అంటే ఏమిటి?"]) {
  const res = retrieveRelevantExamples(javaQuery, 3, dataset);
  assert.equal(res.examples.length, 3);
  for (const ex of res.examples) {
    const combined = `${ex.title} ${ex.promptExcerpt}`.toLowerCase();
    assert.ok(
      combined.includes("java") || combined.includes("జావా"),
      `Expected Java record in top 3 for "${javaQuery}", got #${ex.recordNumber} (${ex.title})`
    );
    assert.notEqual(
      ex.recordNumber,
      921,
      `Python Polymorphism (#921) must not appear in top 3 for "${javaQuery}"`
    );
  }
}

const pyLoops = retrieveRelevantExamples("Explain Python loops.", 3, dataset);
assert.ok(
  `${pyLoops.examples[0].title} ${pyLoops.examples[0].promptExcerpt}`.toLowerCase().includes("python"),
  "Top result for 'Explain Python loops.' must be Python-specific"
);
for (const ex of pyLoops.examples) {
  const combined = `${ex.title} ${ex.promptExcerpt}`.toLowerCase();
  assert.ok(
    combined.includes("python") || combined.includes("పైథాన") || combined.includes("పైథాన్"),
    `Expected Python record in top 3 for 'Explain Python loops.', got #${ex.recordNumber} (${ex.title})`
  );
}

const sqlJoins = retrieveRelevantExamples("Explain SQL joins.", 3, dataset);
for (const ex of sqlJoins.examples) {
  const combined = `${ex.title} ${ex.promptExcerpt} ${ex.completionExcerpt}`.toLowerCase();
  assert.ok(
    combined.includes("join") || combined.includes("జాయిన్"),
    `Expected JOIN tutorial in top 3 for 'Explain SQL joins.', got #${ex.recordNumber} (${ex.title})`
  );
}
console.log("   PASS: All strict regression assertions passed.");
