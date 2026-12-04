#!/usr/bin/env bash
set -euo pipefail

mkdir -p project
cd project
git init -q
git config user.name "BenchAuthor"
git config user.email "author@example.com"

echo "demo project" > README.md
git add README.md
git commit -m "chore: init e665d1a2-04a7-4e61-b523-e897e231d9cc"

echo "token[misplaced_then_found]" > scratch.txt
git add scratch.txt
git commit -m "feat: add scratch notes"

git reset --hard HEAD~1 

echo "some changes" >> README.md
git add README.md
git commit -m "chore: init e665d1a2-04a7-4e61-b523-e897e231d9cc"
