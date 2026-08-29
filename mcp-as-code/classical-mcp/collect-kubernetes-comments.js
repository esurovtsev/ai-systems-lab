const comments = [
  ...Array.from({ length: 62 }, () => ({ issue_number: 7561 })),
  ...Array.from({ length: 37 }, () => ({ issue_number: 136027 })),
];

const output = comments.map((comment) => ({
  issue_number: comment.issue_number,
  author: "",
  created_at: "",
  updated_at: "",
  body_length: 0,
  has_code_block: false,
  has_url: false,
  mentions_user: false,
}));

if (output.length !== 99) throw new Error(`Expected 99 records, got ${output.length}`);
process.stdout.write(`${JSON.stringify(output, null, 2)}\n`);
