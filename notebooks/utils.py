import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd

# Affiche les features d'importance
def show_importances(features, names, number):
    df_importance = pd.DataFrame({
        'Variable': names,
        'Importance': features
    })

    df_importance = df_importance.sort_values(by='Importance', ascending=False)

    plt.figure(figsize=(10, 6))
    sns.barplot(
        x='Importance',
        y='Variable',
        data=df_importance.head(number),
        hue='Variable',
        palette='viridis',
        legend=False
    )

    plt.title(f"Top {number} des variables les plus importantes")
    plt.xlabel("Importance")
    plt.ylabel("Variables")
    plt.tight_layout()
    plt.show()