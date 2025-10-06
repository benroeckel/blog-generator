import os
import google.generativeai as genai
import simplejson as json
from flask import Flask, render_template, request
from dotenv import load_dotenv
from types import SimpleNamespace

load_dotenv()
app = Flask(__name__)
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# GEÄNDERT: Die Funktion akzeptiert jetzt auch eine Wortanzahl
def start_conversation(bullet_points, keyword, tonality, target_audience, word_count):
    
    # NEU: Baut die Anweisung für die Wortanzahl dynamisch ein
    word_count_instruction = ""
    if word_count:
        word_count_instruction = f"* **Wortanzahl:** Der Beitrag soll eine maximale Länge von {word_count} haben."

    master_prompt = f"""
**Anweisung an die KI:**
Erstelle einen Blogbeitrag im Stil eines professionellen, optimistischen und partnerschaftlichen Innovators.
{word_count_instruction}
* **Tonalität:** Der Stil soll '{tonality}' sein.
* **Zielgruppe:** Der Text richtet sich primär an '{target_audience}'.

Beginne mit einer klaren Überschrift und einer einleitenden Zusammenfassung, die den innovativen Charakter des Themas betont. Gliedere den Text mit aussagekräftigen Zwischenüberschriften. Verwende eine positive, zukunftsorientierte Sprache und hebe die Synergien und den Mehrwert für alle Beteiligten (Landwirte, Kommunen, Umwelt) hervor. Integriere konkrete Daten und Fakten, um Glaubwürdigkeit zu schaffen. Betone die Bedeutung von lokaler Zusammenarbeit und Partnerschaft. Schließe mit einem zusammenfassenden Ausblick, der die Wichtigkeit des Projekts für die Energiewende und die regionale Entwicklung unterstreicht.

**WICHTIGE Formatierungsregeln:**
* Umschließe jede Zwischenüberschrift mit den speziellen Tags [H] und [/H]. Beispiel: `[H]Das ist eine Überschrift[/H]`.
* Das Hauptkeyword für SEO lautet: "{keyword}".
* Erstelle ganz am Ende des Textes, nach einer Trennlinie (***), eine SEO-Meta-Beschreibung (maximal 155 Zeichen).

**Hier sind die Stichpunkte, aus denen du den Artikel erstellen sollst:**
{bullet_points}
"""
    try:
        model = genai.GenerativeModel('gemini-2.0-flash')
        chat = model.start_chat(history=[])
        response = chat.send_message(master_prompt)
        return chat.history
    except Exception as e:
        error_text = f"Ein Fehler mit der Google AI API ist aufgetreten: {e}"
        error_part = SimpleNamespace(text=error_text)
        error_message_obj = SimpleNamespace(role='model', parts=[error_part])
        return [error_message_obj]

def continue_conversation(history, new_message):
    try:
        model = genai.GenerativeModel('gemini-2.0-flash')
        chat = model.start_chat(history=history)
        response = chat.send_message(new_message)
        return chat.history
    except Exception as e:
        error_text = f"Ein Fehler mit der Google AI API ist aufgetreten: {e}"
        error_part = SimpleNamespace(text=error_text)
        error_message_obj = SimpleNamespace(role='model', parts=[error_part])
        history.append(error_message_obj)
        return history

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/generate', methods=['POST'])
def generate():
    # GEÄNDERT: Liest die neuen Werte aus dem Formular aus
    bullet_points = request.form['bullet_points']
    keyword = request.form['keyword']
    tonality = request.form['tonality']
    target_audience = request.form['target_audience']
    word_count = request.form['word_count'] # NEU
    
    # GEÄNDERT: Übergibt die neuen Werte an die Konversations-Funktion
    conversation_history = start_conversation(bullet_points, keyword, tonality, target_audience, word_count)
    history_json = json.dumps([{'role': msg.role, 'parts': [part.text for part in msg.parts]} for msg in conversation_history])
    return render_template('result.html', conversation_history=conversation_history, history_json=history_json)

@app.route('/chat', methods=['POST'])
def chat():
    history_json = request.form['history_json']
    new_message = request.form['new_message']
    history = json.loads(history_json)
    updated_history = continue_conversation(history, new_message)
    updated_history_json = json.dumps([{'role': msg.role, 'parts': [part.text for part in msg.parts]} for msg in updated_history])
    return render_template('result.html', conversation_history=updated_history, history_json=updated_history_json)

# Route zum Generieren von Stichpunkten
@app.route('/generate-bullet-points', methods=['POST'])
def generate_bullet_points():
    topic = request.json.get('topic')
    # GEÄNDERT: Prompt fragt jetzt auch nach einem Keyword
    prompt = f"""Erstelle für einen Blog-Post über das Thema '{topic}' die folgenden zwei Dinge:
1. Ein Hauptkeyword für SEO (markiere es mit `Hauptkeyword:`).
2. Eine Liste mit 3-5 prägnanten, informativen Stichpunkten (beginnend mit `*`).

Die Stichpunkte sollten die Kernaspekte des Themas abdecken und als Grundlage für einen detaillierten Artikel dienen."""
    try:
        model = genai.GenerativeModel('gemini-2.0-flash')
        response = model.generate_content(prompt)
        
        full_text = response.text
        keyword = ""
        bullet_points = ""

        # GEÄNDERT: Logik zum Extrahieren von Keyword und Stichpunkten
        lines = full_text.split('\n')
        keyword_found = False
        for line in lines:
            if "Hauptkeyword:" in line and not keyword_found:
                keyword = line.replace("Hauptkeyword:", "").strip()
                keyword_found = True
            elif line.strip().startswith('*'):
                bullet_points += line + '\n'

        # Fallback, falls die Extraktion nicht wie erwartet funktioniert
        if not bullet_points:
            bullet_points = full_text
            
        return {"ideas": bullet_points.strip(), "keyword": keyword}
            
    except Exception as e:
        return {"error": str(e)}, 500

if __name__ == '__main__':
    app.run(debug=True)
