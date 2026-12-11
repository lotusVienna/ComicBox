FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY GalleryToCbxWeb.csproj ./
RUN dotnet restore
COPY Program.cs ./
RUN dotnet publish -c Release -o /app --no-restore
FROM mcr.microsoft.com/playwright/dotnet:v1.49.0-noble
WORKDIR /app
COPY --from=build /app ./
ENV DATA_DIR=/data CONFIG_DIR=/config PORT=8781
VOLUME ["/data", "/config"]
EXPOSE 8781
ENTRYPOINT ["dotnet", "GalleryToCbxWeb.dll"]
