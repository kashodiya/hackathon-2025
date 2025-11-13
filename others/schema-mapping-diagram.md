```mermaid
graph TB
    subgraph "SQLite (11 Tables)"
        Artist["🎤 Artist<br/>275 records"]
        Album["💿 Album<br/>347 records"]
        Track["🎵 Track<br/>3,503 records"]
        Genre["🎸 Genre<br/>25 records"]
        MediaType["📀 MediaType<br/>5 records"]
        Customer["👤 Customer<br/>59 records"]
        Invoice["📄 Invoice<br/>412 records"]
        InvoiceLine["📝 InvoiceLine<br/>2,240 records"]
        Employee["👔 Employee<br/>8 records"]
        Playlist["📋 Playlist<br/>18 records"]
        PlaylistTrack["🎶 PlaylistTrack<br/>8,715 records"]
    end

    subgraph "DynamoDB (4 Tables)"
        MusicCatalog["🎼 MusicCatalog<br/>~4,125 items<br/>PK: ARTIST#/ALBUM#<br/>SK: METADATA/TRACK#"]
        CustomerOrders["🛒 CustomerOrders<br/>~2,711 items<br/>PK: CUSTOMER#<br/>SK: PROFILE/ORDER#"]
        Playlists["📚 Playlists<br/>~18+ items<br/>PK: PLAYLIST#<br/>SK: METADATA/TRACKS_PAGE#"]
        EmployeeManagement["👥 EmployeeManagement<br/>8 items<br/>PK: EMPLOYEE#<br/>SK: PROFILE"]
    end

    Artist --> MusicCatalog
    Album --> MusicCatalog
    Track --> MusicCatalog
    Genre --> MusicCatalog
    MediaType --> MusicCatalog
    
    Customer --> CustomerOrders
    Invoice --> CustomerOrders
    InvoiceLine --> CustomerOrders
    
    Playlist --> Playlists
    PlaylistTrack --> Playlists
    
    Employee --> EmployeeManagement
    Employee -.->|Support Rep Info| CustomerOrders

    style MusicCatalog fill:#e1f5fe
    style CustomerOrders fill:#f3e5f5
    style Playlists fill:#e8f5e9
    style EmployeeManagement fill:#fff3e0

```