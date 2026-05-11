#!/bin/bash

# reset_i18n.sh - Complete i18n locale reset script
# This script backs up existing translations and regenerates clean locale files

set -e  # Exit on any error

echo "🌍 Starting complete i18n locale reset..."

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCALES_DIR="${LEETTOOLS_I18N_LOCALES_DIR:-$SCRIPT_DIR/../../i18n/locales}"
SOURCE_ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
LANGUAGES=("en" "zh" "ja")  # All supported languages
BACKUP_DIR="$LOCALES_DIR/backup_$(date +%Y%m%d_%H%M%S)"

echo "📁 Working directory: $SCRIPT_DIR"
echo "🗂️  Source root: $SOURCE_ROOT"
echo "🌐 Languages: ${LANGUAGES[*]}"

# Step 1: Create backup of existing translations
echo ""
echo "📦 Step 1: Creating backup..."
if [ -d "$LOCALES_DIR" ]; then
    mkdir -p "$BACKUP_DIR"

    # Backup all locale files
    for lang in "${LANGUAGES[@]}"; do
        lang_dir="$LOCALES_DIR/$lang"
        if [ -d "$lang_dir" ]; then
            echo "   Backing up $lang locale..."
            cp -r "$lang_dir" "$BACKUP_DIR/"
        fi
    done

    # Backup messages.pot if it exists
    if [ -f "$LOCALES_DIR/messages.pot" ]; then
        echo "   Backing up messages.pot..."
        cp "$LOCALES_DIR/messages.pot" "$BACKUP_DIR/"
    fi

    echo "✅ Backup created in: $BACKUP_DIR"
else
    echo "⚠️  No existing locales directory found, skipping backup"
fi

# Step 2: Clean slate - remove all translation files
echo ""
echo "🧹 Step 2: Cleaning existing translation files..."
for lang in "${LANGUAGES[@]}"; do
    lang_dir="$LOCALES_DIR/$lang/LC_MESSAGES"
    if [ -d "$lang_dir" ]; then
        echo "   Removing $lang translation files..."
        rm -f "$lang_dir/messages.po"
        rm -f "$lang_dir/messages.mo"
    fi
done

# Remove main .pot file
if [ -f "$LOCALES_DIR/messages.pot" ]; then
    echo "   Removing messages.pot..."
    rm -f "$LOCALES_DIR/messages.pot"
fi

echo "✅ Cleanup completed"

# Step 3: Extract all translatable strings from source code
echo ""
echo "🔍 Step 3: Extracting translatable strings from source code..."
mkdir -p "$LOCALES_DIR"

if [ ! -f "$SCRIPT_DIR/babel.cfg" ]; then
    echo "❌ Error: babel.cfg not found in $SCRIPT_DIR"
    echo "   Please ensure you're running this script from the i18n directory"
    exit 1
fi

echo "   Running pybabel extract from source root to generate relative paths..."
# Change to source root directory to generate relative paths
cd "$SOURCE_ROOT"
pybabel extract -F "$SCRIPT_DIR/babel.cfg" -k _ -o "$LOCALES_DIR/messages.pot" .
cd "$SCRIPT_DIR"

if [ ! -f "$LOCALES_DIR/messages.pot" ]; then
    echo "❌ Error: Failed to generate messages.pot"
    exit 1
fi

# Count extracted strings
string_count=$(grep -c "^msgid " "$LOCALES_DIR/messages.pot" || echo "0")
echo "✅ Extracted $string_count translatable strings"

# Step 4: Initialize fresh translation files for each language
echo ""
echo "🏗️  Step 4: Initializing fresh translation files..."
for lang in "${LANGUAGES[@]}"; do
    echo "   Initializing $lang locale..."

    # Create directory structure if it doesn't exist
    lang_messages_dir="$LOCALES_DIR/$lang/LC_MESSAGES"
    mkdir -p "$lang_messages_dir"

    # Initialize the .po file
    pybabel init -i "$LOCALES_DIR/messages.pot" -d "$LOCALES_DIR" -l "$lang"

    if [ -f "$lang_messages_dir/messages.po" ]; then
        echo "   ✅ $lang locale initialized successfully"
    else
        echo "   ❌ Failed to initialize $lang locale"
    fi
done

# Step 5: Compile the translation files
echo ""
echo "⚙️  Step 5: Compiling translation files..."
pybabel compile -d "$LOCALES_DIR"

# Verify compilation
compiled_count=0
for lang in "${LANGUAGES[@]}"; do
    mo_file="$LOCALES_DIR/$lang/LC_MESSAGES/messages.mo"
    if [ -f "$mo_file" ]; then
        compiled_count=$((compiled_count + 1))
        echo "   ✅ $lang compiled successfully"
    else
        echo "   ⚠️  $lang compilation may have issues"
    fi
done

# Step 6: Summary and next steps
echo ""
echo "🎉 i18n Reset Complete!"
echo "===================="
echo "📊 Summary:"
echo "   • Extracted strings: $string_count"
echo "   • Languages processed: ${#LANGUAGES[@]}"
echo "   • Compiled locales: $compiled_count"
echo "   • Backup location: $BACKUP_DIR"
echo ""
echo "📝 Next Steps:"
echo "   1. Translate empty msgstr entries in .po files:"
for lang in "${LANGUAGES[@]}"; do
    echo "      - $LOCALES_DIR/$lang/LC_MESSAGES/messages.po"
done
echo "   2. After translating, run: pybabel compile -d $LOCALES_DIR"
echo "   3. Test your application with different language settings"
echo ""
echo "🧪 Validate with: ./check_i18n.sh"
echo ""
